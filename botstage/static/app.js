// BotStage : petits scripts du dashboard (sans dépendance)
const CSRF = document.querySelector('meta[name="csrf"]').content;

function suivreEnvoi() {
  const bloc = document.getElementById("envoi");
  if (!bloc || bloc.dataset.enCours !== "1") return;
  const barre = document.getElementById("barre");
  const texte = document.getElementById("texte-progression");
  const message = document.getElementById("message-etat");
  const liste = document.getElementById("evenements");

  async function rafraichir() {
    let etat;
    try {
      etat = await (await fetch("/api/etat")).json();
    } catch (e) {
      setTimeout(rafraichir, 3000);
      return;
    }
    const pct = etat.total ? Math.round((100 * etat.faits) / etat.total) : 0;
    barre.style.width = pct + "%";
    texte.textContent =
      `${etat.faits}/${etat.total} · ✅ ${etat.reussis} · ❌ ${etat.echecs}` +
      (etat.prochain_dans ? ` · prochain mail dans ${etat.prochain_dans} s` : "");
    message.textContent = etat.message;
    liste.innerHTML = "";
    etat.evenements.slice().reverse().forEach((e) => {
      const li = document.createElement("li");
      li.className = e.ok ? "ok" : "ko";
      li.textContent = `${e.heure} · ${e.email}` + (e.ok ? "" : ` · ${e.detail}`);
      liste.appendChild(li);
    });
    if (etat.en_cours) {
      setTimeout(rafraichir, 1000);
    } else {
      setTimeout(() => window.location.reload(), 800);
    }
  }
  rafraichir();
}

function editeurMessage() {
  const sujet = document.getElementById("sujet");
  const corps = document.getElementById("corps");
  const apSujet = document.getElementById("apercu-sujet");
  const apCorps = document.getElementById("apercu-corps");
  const alerte = document.getElementById("apercu-alerte");
  let dernierChamp = corps;
  let minuteur;

  async function apercu() {
    const rep = await fetch("/api/apercu", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF": CSRF },
      body: JSON.stringify({ sujet: sujet.value, corps: corps.value }),
    });
    const d = await rep.json();
    apSujet.textContent = d.sujet || "(sujet vide)";
    apCorps.textContent = d.corps || "(message vide)";
    if (d.inconnues.length) {
      alerte.hidden = false;
      alerte.textContent = "Variables inconnues : " + d.inconnues.map((v) => `{${v}}`).join(", ");
    } else {
      alerte.hidden = true;
    }
  }
  function planifier() {
    clearTimeout(minuteur);
    minuteur = setTimeout(apercu, 250);
  }
  [sujet, corps].forEach((champ) => {
    champ.addEventListener("input", planifier);
    champ.addEventListener("focus", () => (dernierChamp = champ));
  });
  document.querySelectorAll(".puce[data-var]").forEach((bouton) => {
    bouton.addEventListener("click", () => {
      const champ = dernierChamp;
      const debut = champ.selectionStart ?? champ.value.length;
      const fin = champ.selectionEnd ?? champ.value.length;
      champ.value = champ.value.slice(0, debut) + bouton.dataset.var + champ.value.slice(fin);
      champ.focus();
      champ.selectionStart = champ.selectionEnd = debut + bouton.dataset.var.length;
      planifier();
    });
  });
  // Prévenir si on quitte la page sans enregistrer
  let modifie = false;
  [sujet, corps].forEach((c) => c.addEventListener("input", () => (modifie = true)));
  document.getElementById("form-message").addEventListener("submit", () => (modifie = false));
  window.addEventListener("beforeunload", (e) => {
    if (modifie) e.preventDefault();
  });
  apercu();
}

function detectionFournisseur() {
  const email = document.getElementById("email");
  const host = document.getElementById("smtp_host");
  const port = document.getElementById("smtp_port");
  const info = document.getElementById("fournisseur");
  const aide = document.getElementById("aide-mdp");
  email.addEventListener("change", async () => {
    const f = await (await fetch("/api/fournisseur?email=" + encodeURIComponent(email.value))).json();
    if (!f.host) {
      info.textContent = "Fournisseur non reconnu : renseigne le serveur SMTP ci-dessous.";
      host.closest("details").open = true;
      return;
    }
    info.textContent = `${f.nom} détecté.`;
    host.value = f.host;
    port.value = f.port;
    aide.innerHTML = "";
    aide.append("Ce n'est pas ton mot de passe habituel. ");
    const a = document.createElement("a");
    a.href = f.aide;
    a.target = "_blank";
    a.rel = "noopener";
    a.textContent = `Créer un mot de passe d'application (${f.nom})`;
    aide.append(a);
  });
}
