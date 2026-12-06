/*
 * Page de connexion / inscription.
 *
 * Principe : on envoie les identifiants à l'API (fetch). Si la connexion
 * réussit, le serveur renvoie un jeton JWT que l'on garde dans le
 * localStorage du navigateur, puis on redirige vers /chat.
 */
"use strict"; // mode strict : le navigateur signale plus d'erreurs de programmation

// Déjà connecté ? On va directement au chat.
// (Si le jeton est expiré, chat.js le supprimera et nous ramènera ici.)
if (localStorage.getItem("token")) {
  window.location.replace("/chat");
}

// ---------- Éléments de la page ----------
const zoneMessage = document.getElementById("message");
const formConnexion = document.getElementById("form-connexion");
const formInscription = document.getElementById("form-inscription");
const onglets = document.querySelectorAll(".onglet");

// ---------- Affichage des messages ----------
function afficherMessage(texte, type) {
  // textContent (et non innerHTML) : le texte est traité comme du TEXTE, jamais comme du HTML
  zoneMessage.textContent = texte;
  zoneMessage.className = "message " + type; // type = "erreur" ou "succes"
  zoneMessage.hidden = false;
}

function cacherMessage() {
  zoneMessage.hidden = true;
}

// ---------- Onglets Connexion / Inscription ----------
onglets.forEach((onglet) => {
  onglet.addEventListener("click", () => {
    onglets.forEach((o) => o.classList.toggle("actif", o === onglet));
    // On montre le formulaire de l'onglet cliqué, on cache l'autre
    formConnexion.hidden = onglet.dataset.cible !== "form-connexion";
    formInscription.hidden = onglet.dataset.cible !== "form-inscription";
    cacherMessage();
  });
});

// ---------- Appel de l'API ----------
// Envoie des données en JSON (POST) et retourne la réponse JSON.
async function envoyerJson(url, donnees) {
  const reponse = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(donnees),
  });

  let corps = {};
  try {
    corps = await reponse.json();
  } catch (e) {
    // réponse sans JSON : on garde un objet vide
  }

  if (!reponse.ok) {
    if (reponse.status === 422) {
      // 422 = données refusées par la validation Pydantic du serveur
      throw new Error("Données invalides : vérifie le nom et le mot de passe.");
    }
    // Pour 401 / 409, le serveur envoie un message clair dans "detail"
    const message = typeof corps.detail === "string"
      ? corps.detail
      : "Erreur du serveur (code " + reponse.status + ")";
    throw new Error(message);
  }
  return corps;
}

// ---------- Connexion ----------
async function seConnecter(username, password) {
  const resultat = await envoyerJson("/api/auth/login", { username, password });
  // On mémorise le jeton : il sera envoyé à chaque requête et au WebSocket
  localStorage.setItem("token", resultat.access_token);
  localStorage.setItem("username", resultat.username);
  window.location.replace("/chat");
}

formConnexion.addEventListener("submit", async (evenement) => {
  evenement.preventDefault(); // empêche le rechargement de la page
  cacherMessage();

  const bouton = formConnexion.querySelector("button");
  bouton.disabled = true; // évite le double clic pendant la requête
  try {
    await seConnecter(
      document.getElementById("connexion-nom").value.trim(),
      document.getElementById("connexion-mdp").value
    );
  } catch (erreur) {
    afficherMessage(erreur.message, "erreur");
    bouton.disabled = false;
  }
});

// ---------- Inscription (puis connexion automatique) ----------
formInscription.addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  cacherMessage();

  const bouton = formInscription.querySelector("button");
  bouton.disabled = true;

  const username = document.getElementById("inscription-nom").value.trim();
  const password = document.getElementById("inscription-mdp").value;

  try {
    await envoyerJson("/api/auth/register", { username, password });
    await seConnecter(username, password);
  } catch (erreur) {
    afficherMessage(erreur.message, "erreur");
    bouton.disabled = false;
  }
});