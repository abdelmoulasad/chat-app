/*
 * Logique de la page de chat.
 *
 *  1. Vérifie qu'on est connecté (sinon retour à la page de connexion)
 *  2. Charge les salons, permet d'en créer et d'en choisir un
 *  3. Charge l'historique du salon (HTTP) puis ouvre le WebSocket
 *  4. Affiche en direct : messages, utilisateurs connectés, "X écrit..."
 *  5. Se reconnecte automatiquement si la connexion est coupée
 *
 *  SÉCURITÉ XSS : tout texte venant d'un utilisateur est inséré avec
 *  `textContent` (traité comme du texte brut). On n'utilise JAMAIS innerHTML
 *  avec ces données : un message "<script>alert(1)</script>" s'affichera tel quel.
 */
"use strict";

// =====================================================================
// 1. ÉTAT DE L'APPLICATION
// =====================================================================
const token = localStorage.getItem("token");
const monNom = localStorage.getItem("username") || "";

let salonCourant = null;      // salon affiché : { id, name }
let socket = null;            // connexion WebSocket active
let tentatives = 0;           // nombre d'échecs de connexion consécutifs
let minuterieReconnexion = null;
let dernierSignalEcriture = 0; // pour ne pas envoyer "typing" à chaque touche

const idsAffiches = new Set();   // ids des messages déjà affichés (évite les doublons)
const ecrivains = new Map();     // utilisateurs en train d'écrire : nom -> minuterie

// =====================================================================
// 2. ÉLÉMENTS DE LA PAGE
// =====================================================================
const listeSalons = document.getElementById("liste-salons");
const listeUtilisateurs = document.getElementById("liste-utilisateurs");
const compteur = document.getElementById("compteur");
const titreSalon = document.getElementById("titre-salon");
const statut = document.getElementById("statut");
const bandeauErreur = document.getElementById("erreur");
const conteneurMessages = document.getElementById("messages");
const indicateurEcriture = document.getElementById("indicateur-ecriture");
const formMessage = document.getElementById("form-message");
const champMessage = document.getElementById("champ-message");
const boutonEnvoyer = document.getElementById("bouton-envoyer");
const formSalon = document.getElementById("form-salon");
const champSalon = document.getElementById("champ-salon");

// =====================================================================
// 3. DÉMARRAGE
// =====================================================================
if (!token) {
  // Pas de jeton : accès interdit au chat
  window.location.replace("/");
} else {
  demarrer();
}

async function demarrer() {
  document.getElementById("nom-utilisateur").textContent = monNom;
  try {
    const salons = await chargerSalons();
    // On ouvre le salon "Général" s'il existe, sinon le premier
    const defaut = salons.find((s) => s.name === "Général") || salons[0];
    if (defaut) {
      await choisirSalon(defaut);
    }
  } catch (erreur) {
    afficherErreur(erreur.message);
  }
}

// =====================================================================
// 4. APPELS À L'API (HTTP) AVEC LE JETON
// =====================================================================
async function api(url, options = {}) {
  const reponse = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + token, // le "badge" JWT
      ...(options.headers || {}),
    },
  });

  if (reponse.status === 401) {
    // Jeton absent, falsifié ou expiré : on déconnecte
    deconnexion();
    throw new Error("Session expirée");
  }

  let corps = null;
  try {
    corps = await reponse.json();
  } catch (e) {
    // pas de JSON dans la réponse
  }

  if (!reponse.ok) {
    if (reponse.status === 422) {
      throw new Error("Données invalides");
    }
    throw new Error(corps && typeof corps.detail === "string"
      ? corps.detail
      : "Erreur du serveur (code " + reponse.status + ")");
  }
  return corps;
}

// =====================================================================
// 5. DÉCONNEXION
// =====================================================================
function deconnexion() {
  // Avec JWT, "se déconnecter" = oublier le jeton côté client
  localStorage.removeItem("token");
  localStorage.removeItem("username");
  fermerSocket();
  window.location.replace("/");
}

document.getElementById("bouton-deconnexion").addEventListener("click", deconnexion);

// =====================================================================
// 6. SALONS
// =====================================================================
async function chargerSalons() {
  const salons = await api("/api/rooms");
  listeSalons.replaceChildren(); // vide la liste

  for (const salon of salons) {
    const li = document.createElement("li");
    const bouton = document.createElement("button");
    bouton.type = "button";
    bouton.className = "salon";
    bouton.dataset.id = salon.id;
    bouton.textContent = "# " + salon.name; // textContent : sécurité XSS
    bouton.addEventListener("click", () => choisirSalon(salon));
    li.appendChild(bouton);
    listeSalons.appendChild(li);
  }
  marquerSalonActif();
  return salons;
}

// Met en surbrillance le salon sélectionné
function marquerSalonActif() {
  listeSalons.querySelectorAll(".salon").forEach((bouton) => {
    const actif = salonCourant !== null && Number(bouton.dataset.id) === salonCourant.id;
    bouton.classList.toggle("actif", actif);
  });
}

async function choisirSalon(salon) {
  fermerMenu();
  if (salonCourant && salonCourant.id === salon.id) {
    return; // déjà dans ce salon
  }

  // On quitte proprement l'ancien salon
  fermerSocket();
  salonCourant = salon;
  tentatives = 0;
  titreSalon.textContent = "# " + salon.name;
  conteneurMessages.replaceChildren();
  idsAffiches.clear();
  reinitialiserEcrivains();
  afficherPresence([]);
  marquerSalonActif();
  afficherStatut("connexion");

  // 1) On charge d'abord l'historique, 2) puis on ouvre le temps réel
  try {
    await chargerHistorique(salon.id);
  } catch (erreur) {
    afficherErreur(erreur.message);
  }
  // L'utilisateur a peut-être changé de salon pendant le chargement
  if (salonCourant && salonCourant.id === salon.id) {
    connecterWebSocket();
  }
}

// Création d'un salon
formSalon.addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  const nom = champSalon.value.trim();
  if (!nom) {
    return;
  }
  try {
    const salon = await api("/api/rooms", {
      method: "POST",
      body: JSON.stringify({ name: nom }),
    });
    champSalon.value = "";
    await chargerSalons();
    await choisirSalon(salon);
  } catch (erreur) {
    afficherErreur(erreur.message);
  }
});

// =====================================================================
// 7. HISTORIQUE ET AFFICHAGE DES MESSAGES
// =====================================================================
async function chargerHistorique(idSalon) {
  const messages = await api("/api/rooms/" + idSalon + "/messages?limit=100");
  if (!salonCourant || salonCourant.id !== idSalon) {
    return; // l'utilisateur a changé de salon entre-temps
  }
  for (const message of messages) {
    ajouterMessage(message);
  }
  defilerEnBas();
}

function formaterHeure(dateIso) {
  const date = new Date(dateIso); // le navigateur convertit l'UTC en heure locale
  const options = { hour: "2-digit", minute: "2-digit" };
  if (date.toDateString() !== new Date().toDateString()) {
    // Message d'un autre jour : on ajoute la date
    options.day = "2-digit";
    options.month = "2-digit";
  }
  return date.toLocaleString("fr-FR", options);
}

function estEnBas() {
  // vrai si l'utilisateur est (presque) en bas de la liste
  const distance = conteneurMessages.scrollHeight
    - conteneurMessages.scrollTop - conteneurMessages.clientHeight;
  return distance < 80;
}

function defilerEnBas() {
  conteneurMessages.scrollTop = conteneurMessages.scrollHeight;
}

function ajouterMessage(message) {
  // Évite d'afficher deux fois le même message (ex : après une reconnexion)
  if (idsAffiches.has(message.id)) {
    return;
  }
  idsAffiches.add(message.id);

  const enBas = estEnBas(); // on mesure AVANT d'ajouter
  const estMoi = message.username === monNom;

  // On construit le message avec createElement + textContent (jamais innerHTML)
  const article = document.createElement("article");
  article.className = "message-chat" + (estMoi ? " moi" : "");

  const entete = document.createElement("header");
  const auteur = document.createElement("span");
  auteur.className = "auteur";
  auteur.textContent = message.username;
  const heure = document.createElement("time");
  heure.dateTime = message.created_at;
  heure.textContent = formaterHeure(message.created_at);
  entete.append(auteur, heure);

  const texte = document.createElement("p");
  texte.className = "texte";
  texte.textContent = message.content;

  article.append(entete, texte);
  conteneurMessages.appendChild(article);

  // On suit la conversation, sauf si l'utilisateur relit d'anciens messages
  if (enBas || estMoi) {
    defilerEnBas();
  }
}

// =====================================================================
// 8. WEBSOCKET + RECONNEXION AUTOMATIQUE
// =====================================================================
function connecterWebSocket() {
  if (!salonCourant) {
    return;
  }
  const idSalon = salonCourant.id;

  // ws:// en local (HTTP), wss:// (chiffré) en production (HTTPS)
  const protocole = window.location.protocol === "https:" ? "wss" : "ws";
  const url = protocole + "://" + window.location.host + "/ws/" + idSalon
    + "?token=" + encodeURIComponent(token);

  const ws = new WebSocket(url);
  socket = ws;
  afficherStatut("connexion");

  ws.onopen = async () => {
    const etaitReconnexion = tentatives > 0;
    tentatives = 0;
    afficherStatut("connecte");
    if (etaitReconnexion) {
      // On récupère les messages manqués pendant la coupure
      try {
        await chargerHistorique(idSalon);
      } catch (e) {
        // pas grave : le temps réel continue
      }
    }
  };

  ws.onmessage = (evenement) => {
    let donnees;
    try {
      donnees = JSON.parse(evenement.data);
    } catch (e) {
      return; // message illisible : on l'ignore
    }

    switch (donnees.type) {
      case "message":
        ajouterMessage(donnees);
        retirerEcrivain(donnees.username); // il a fini d'écrire
        break;
      case "typing":
        signalerEcriture(donnees.username);
        break;
      case "presence":
        afficherPresence(donnees.users);
        break;
      case "error":
        afficherErreur(donnees.detail);
        break;
    }
  };

  ws.onclose = () => {
    if (socket !== ws) {
      return; // ancienne connexion (salon changé) : on ignore
    }
    afficherStatut("deconnecte");
    afficherPresence([]);
    reinitialiserEcrivains();
    planifierReconnexion(idSalon);
  };
  // En cas d'erreur réseau, "onclose" est toujours appelé juste après
}

function planifierReconnexion(idSalon) {
  tentatives += 1;
  // Délai croissant : 1 s, 2 s, 4 s, 8 s puis 15 s maximum (évite de surcharger le serveur)
  const delai = Math.min(1000 * 2 ** (tentatives - 1), 15000);
  afficherStatut("reconnexion", Math.round(delai / 1000));

  minuterieReconnexion = setTimeout(async () => {
    if (!salonCourant || salonCourant.id !== idSalon) {
      return;
    }
    // Le serveur refuse les jetons invalides sans donner de raison au WebSocket.
    // On teste donc le jeton en HTTP : s'il est expiré, api() nous déconnecte.
    try {
      await api("/api/auth/me");
    } catch (e) {
      if (!localStorage.getItem("token")) {
        return; // session terminée : on s'arrête
      }
      // sinon c'est une panne réseau : on retente quand même
    }
    connecterWebSocket();
  }, delai);
}

// Ferme la connexion SANS déclencher la reconnexion automatique
function fermerSocket() {
  clearTimeout(minuterieReconnexion);
  if (socket) {
    socket.onclose = null;
    socket.onmessage = null;
    socket.close();
    socket = null;
  }
}

function socketOuvert() {
  return socket !== null && socket.readyState === WebSocket.OPEN;
}

// =====================================================================
// 9. ENVOI DES MESSAGES ET INDICATEUR "EN TRAIN D'ÉCRIRE"
// =====================================================================
formMessage.addEventListener("submit", (evenement) => {
  evenement.preventDefault();
  const contenu = champMessage.value.trim();
  if (!contenu || !socketOuvert()) {
    return;
  }
  socket.send(JSON.stringify({ type: "message", content: contenu }));
  champMessage.value = "";
  dernierSignalEcriture = 0;
});

// À chaque frappe, on prévient les autres (au maximum une fois toutes les 2 secondes)
champMessage.addEventListener("input", () => {
  const maintenant = Date.now();
  if (socketOuvert() && maintenant - dernierSignalEcriture > 2000) {
    dernierSignalEcriture = maintenant;
    socket.send(JSON.stringify({ type: "typing" }));
  }
});

function signalerEcriture(nom) {
  if (nom === monNom) {
    return; // ne pas s'afficher soi-même (cas de 2 onglets ouverts)
  }
  clearTimeout(ecrivains.get(nom));
  // Sans nouveau signal pendant 3 s, on considère qu'il a arrêté d'écrire
  ecrivains.set(nom, setTimeout(() => retirerEcrivain(nom), 3000));
  afficherEcrivains();
}

function retirerEcrivain(nom) {
  clearTimeout(ecrivains.get(nom));
  ecrivains.delete(nom);
  afficherEcrivains();
}

function reinitialiserEcrivains() {
  ecrivains.forEach((minuterie) => clearTimeout(minuterie));
  ecrivains.clear();
  afficherEcrivains();
}

function afficherEcrivains() {
  const noms = [...ecrivains.keys()];
  let texte = "";
  if (noms.length === 1) {
    texte = noms[0] + " est en train d'écrire...";
  } else if (noms.length === 2) {
    texte = noms[0] + " et " + noms[1] + " sont en train d'écrire...";
  } else if (noms.length > 2) {
    texte = "Plusieurs personnes sont en train d'écrire...";
  }
  indicateurEcriture.textContent = texte;
}

// =====================================================================
// 10. UTILISATEURS CONNECTÉS, STATUT, ERREURS
// =====================================================================
function afficherPresence(noms) {
  listeUtilisateurs.replaceChildren();
  for (const nom of noms) {
    const li = document.createElement("li");
    li.className = "utilisateur";
    const pastille = document.createElement("span");
    pastille.className = "pastille";
    const texte = document.createElement("span");
    texte.textContent = nom === monNom ? nom + " (vous)" : nom;
    li.append(pastille, texte);
    listeUtilisateurs.appendChild(li);
  }
  compteur.textContent = noms.length;
}

function afficherStatut(etat, secondes) {
  const textes = {
    connexion: "Connexion...",
    connecte: "Connecté",
    deconnecte: "Déconnecté",
    reconnexion: "Reconnexion dans " + secondes + " s...",
  };
  statut.className = "statut " + etat;
  statut.textContent = "● " + (textes[etat] || "");

  // On ne peut écrire que si le WebSocket est ouvert
  const actif = etat === "connecte";
  champMessage.disabled = !actif;
  boutonEnvoyer.disabled = !actif;
  // Sur ordinateur on remet le curseur dans le champ (pas sur mobile : le clavier surgirait)
  if (actif && !window.matchMedia("(pointer: coarse)").matches) {
    champMessage.focus();
  }
}

let minuterieErreur = null;
function afficherErreur(texte) {
  bandeauErreur.textContent = texte;
  bandeauErreur.hidden = false;
  clearTimeout(minuterieErreur);
  minuterieErreur = setTimeout(() => {
    bandeauErreur.hidden = true;
  }, 5000);
}

// =====================================================================
// 11. MENU MOBILE
// =====================================================================
function fermerMenu() {
  document.body.classList.remove("menu-ouvert");
}

document.getElementById("bouton-menu").addEventListener("click", () => {
  document.body.classList.toggle("menu-ouvert");
});
document.getElementById("voile").addEventListener("click", fermerMenu);