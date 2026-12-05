
import { useEffect, useState } from "react";

import {
  analyserFacture,
  obtenirFactures,
  sauvegarderFacture,
  exporterExcel,
  obtenirLienExcel,
} from "./services/api";

import "./App.css";


// ==================================================
// CHAMPS VIDES
// ==================================================

const champsVides = {
  numero_facture: "",
  fournisseur: "",
  date: "",
  client: "",
  total_ht: "",
  total_tva: "",
  total_ttc: "",
};


// ==================================================
// CONVERSION DES MONTANTS
// ==================================================

function convertirMontant(valeur) {

  if (
    valeur === null ||
    valeur === undefined ||
    valeur === ""
  ) {
    return 0;
  }

  let texte = String(valeur)
    .replace(/\s/g, "")
    .replace(/[^\d,.-]/g, "");

  if (texte.includes(",") && texte.includes(".")) {

    if (texte.lastIndexOf(",") > texte.lastIndexOf(".")) {
      texte = texte.replace(/\./g, "").replace(",", ".");
    } else {
      texte = texte.replace(/,/g, "");
    }

  } else if (texte.includes(",")) {

    texte = texte.replace(",", ".");
  }

  const nombre = Number(texte);

  return Number.isFinite(nombre) ? nombre : 0;
}


// ==================================================
// COMPOSANT PRINCIPAL
// ==================================================

function App() {

  const [page, setPage] = useState("dashboard");

  const [fichier, setFichier] = useState(null);
  const [apercu, setApercu] = useState("");

  const [chargement, setChargement] = useState(false);
  const [enregistrement, setEnregistrement] = useState(false);
  const [chargementExcel, setChargementExcel] = useState(false);

  const [message, setMessage] = useState("");

  const [facture, setFacture] = useState(champsVides);
  const [factures, setFactures] = useState([]);

  const [texteOCR, setTexteOCR] = useState("");
  const [resultatOCR, setResultatOCR] = useState(null);


  // ==================================================
  // LIBERER L'APERCU
  // ==================================================

  useEffect(() => {

    return () => {

      if (apercu) {
        URL.revokeObjectURL(apercu);
      }

    };

  }, [apercu]);


  // ==================================================
  // CHARGER LES FACTURES DEPUIS SQLITE
  // ==================================================

  async function chargerFactures() {

    try {

      const resultat = await obtenirFactures();

      if (!resultat.success) {
        throw new Error(
          resultat.message || "Erreur de récupération des factures."
        );
      }

      setFactures(resultat.factures || []);

      return resultat.factures || [];

    } catch (error) {

      console.error(
        "Erreur de chargement des factures :",
        error
      );

      setMessage(
        error.message ||
        "Impossible de charger les factures enregistrées."
      );

      throw error;
    }
  }


  // ==================================================
  // CHARGER LES FACTURES AU DEMARRAGE
  // ==================================================

  useEffect(() => {

    chargerFactures().catch((error) => {
      console.error("Chargement initial impossible :", error);
    });

  }, []);


  // ==================================================
  // SELECTIONNER UNE FACTURE
  // ==================================================

  function choisirFichier(event) {

    const selection = event.target.files?.[0];

    if (!selection) return;

    const extensionsAutorisees = [
      "image/jpeg",
      "image/png",
      "application/pdf",
    ];

    if (!extensionsAutorisees.includes(selection.type)) {

      setMessage(
        "Format non accepté. Choisissez JPG, PNG ou PDF."
      );

      setFichier(null);
      setApercu("");

      return;
    }

    if (selection.size > 10 * 1024 * 1024) {

      setMessage(
        "Le fichier ne doit pas dépasser 10 Mo."
      );

      setFichier(null);
      setApercu("");

      return;
    }

    setFichier(selection);
    setMessage("");
    setResultatOCR(null);
    setFacture(champsVides);
    setTexteOCR("");

    if (apercu) {
      URL.revokeObjectURL(apercu);
    }

    if (selection.type === "application/pdf") {

      setApercu("");

    } else {

      setApercu(URL.createObjectURL(selection));

    }
  }


  // ==================================================
  // LANCER L'ANALYSE OCR
  // ==================================================

  async function lancerOCR() {

    if (!fichier) {

      setMessage(
        "Veuillez d'abord sélectionner une facture."
      );

      return;
    }

    try {

      setChargement(true);
      setMessage("");

      const resultat = await analyserFacture(fichier);

      if (!resultat.success) {
        throw new Error(
          resultat.message || "Échec de l'analyse OCR."
        );
      }

      setTexteOCR(resultat.texte_complet || "");

      setFacture({
        ...champsVides,
        ...(resultat.champs || {}),
      });

      setResultatOCR(resultat);

      setMessage(
        resultat.message || "Analyse terminée avec succès."
      );

      setPage("resultat");

    } catch (error) {

      console.error("Erreur OCR :", error);

      setMessage(
        error.message || "Erreur pendant l'analyse."
      );

    } finally {

      setChargement(false);

    }
  }


  // ==================================================
  // MODIFIER UN CHAMP
  // ==================================================

  function modifierChamp(event) {

    const { name, value } = event.target;

    setFacture((ancienne) => ({
      ...ancienne,
      [name]: value,
    }));
  }


  // ==================================================
  // ENREGISTRER DANS SQLITE
  // ==================================================

  async function enregistrerFacture() {

    if (!resultatOCR) {

      setMessage(
        "Aucune analyse à enregistrer."
      );

      return;
    }

    try {

      setEnregistrement(true);
      setMessage("");

      const donnees = {
        nom_fichier:
          resultatOCR.filename ||
          fichier?.name ||
          "Facture",

        ...facture,

        statut: "Analysée",
      };

      // 1. Envoyer la facture au backend
      // 2. Le backend l'enregistre dans SQLite

      const resultat = await sauvegarderFacture(donnees);

      if (!resultat.success) {
        throw new Error(
          resultat.message || "Erreur d'enregistrement."
        );
      }

      // Récupérer les factures réellement enregistrées
      const facturesActualisees = await obtenirFactures();

      if (!facturesActualisees.success) {
        throw new Error(
          "La facture a été envoyée, mais la liste n'a pas pu être actualisée."
        );
      }

      setFactures(facturesActualisees.factures || []);

      setMessage(
        "Facture enregistrée durablement avec succès."
      );

      setPage("factures");

    } catch (error) {

      console.error(
        "Erreur d'enregistrement :",
        error
      );

      setMessage(
        error.message ||
        "Impossible d'enregistrer la facture."
      );

    } finally {

      setEnregistrement(false);

    }
  }


  // ==================================================
  // EXPORTER VERS EXCEL
  // ==================================================

  async function lancerExportExcel() {

    try {

      setChargementExcel(true);
      setMessage("");

      const resultat = await exporterExcel();

      if (!resultat.success) {
        throw new Error(
          resultat.message || "Erreur pendant l'export Excel."
        );
      }

      setMessage(resultat.message);

    } catch (error) {

      console.error("Erreur Excel :", error);

      setMessage(
        error.message || "Erreur pendant l'export Excel."
      );

    } finally {

      setChargementExcel(false);

    }
  }


  // ==================================================
  // TELECHARGER EXCEL
  // ==================================================

  function telechargerExcel() {

    window.open(obtenirLienExcel(), "_blank");

  }


  // ==================================================
  // STATISTIQUES
  // ==================================================

  const total = factures.length;

  const montantTotal = factures.reduce(
    (somme, f) => somme + convertirMontant(f.total_ttc),
    0
  );


  // ==================================================
  // AFFICHAGE
  // ==================================================

  return (

    <div className="app">

      {/* MENU LATERAL */}

      <aside className="sidebar">

        <div className="logo">

          <span className="logo-icon">F</span>

          <span>
            Facture<span className="logo-blue">Scan</span>
          </span>

        </div>

        <p className="menu-title">
          MENU PRINCIPAL
        </p>

        <button
          className={
            page === "dashboard"
              ? "menu-item active"
              : "menu-item"
          }
          onClick={() => {
            setPage("dashboard");
            setMessage("");
          }}
        >
          <span>▦</span> Tableau de bord
        </button>

        <button
          className={
            page === "importer"
              ? "menu-item active"
              : "menu-item"
          }
          onClick={() => {
            setPage("importer");
            setMessage("");
          }}
        >
          <span>＋</span> Importer une facture
        </button>

        <button
          className={
            page === "resultat"
              ? "menu-item active"
              : "menu-item"
          }
          onClick={() => {
            setPage("resultat");
            setMessage("");
          }}
        >
          <span>▤</span> Résultat OCR
        </button>

        <button
          className={
            page === "factures"
              ? "menu-item active"
              : "menu-item"
          }
          onClick={() => {
            setPage("factures");
            setMessage("");
            chargerFactures().catch(() => {});
          }}
        >
          <span>▣</span> Gestion des factures
        </button>

        <div className="sidebar-bottom">

          <div className="profile-avatar">U</div>

          <div>
            <strong>Utilisateur</strong>
            <small>Administrateur</small>
          </div>

        </div>

      </aside>


      {/* CONTENU PRINCIPAL */}

      <main className="main">

        <header className="topbar">

          <div>
            <h2>Gestion intelligente des factures</h2>

            <p>
              Extraction automatique des informations avec OCR
            </p>
          </div>

          <div className="topbar-badge">
            ● Application OCR
          </div>

        </header>


        {message && (
          <div className="message">
            {message}
          </div>
        )}


        {/* ====================================== */}
        {/* TABLEAU DE BORD */}
        {/* ====================================== */}

        {page === "dashboard" && (

          <section>

            <div className="page-heading">

              <div>
                <h1>Tableau de bord</h1>

                <p>
                  Bienvenue dans votre espace de gestion.
                </p>
              </div>

              <button
                className="primary-btn"
                onClick={() => {
                  setPage("importer");
                  setMessage("");
                }}
              >
                + Nouvelle facture
              </button>

            </div>


            <div className="stats-grid">

              <div className="stat-card">

                <span className="stat-icon blue">▣</span>

                <p>Total des factures analysées</p>

                <h2>{total}</h2>

              </div>


              <div className="stat-card">

                <span className="stat-icon green">✓</span>

                <p>Factures enregistrées</p>

                <h2>{total}</h2>

              </div>


              <div className="stat-card">

                <span className="stat-icon purple">◎</span>

                <p>Montant total TTC</p>

                <h2>{montantTotal.toFixed(2)} DT</h2>

              </div>

            </div>


            <div className="content-card">

              <h3>Commencer</h3>

              <p>
                Importez une facture pour préparer son analyse
                automatique avec OCR.
              </p>

              <button
                className="primary-btn"
                onClick={() => {
                  setPage("importer");
                  setMessage("");
                }}
              >
                Importer une facture
              </button>

            </div>

          </section>
        )}


        {/* ====================================== */}
        {/* IMPORTATION */}
        {/* ====================================== */}

        {page === "importer" && (

          <section>

            <div className="page-heading">

              <div>
                <h1>Importer une facture</h1>

                <p>
                  Sélectionnez le document que vous souhaitez analyser.
                </p>
              </div>

            </div>


            <div className="content-card upload-card">

              <div className="upload-icon">⇧</div>

              <h3>Déposez votre facture ici</h3>

              <p>
                Ou sélectionnez un fichier depuis votre ordinateur.
              </p>


              <label className="primary-btn file-label">

                Choisir un fichier

                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.pdf"
                  onChange={choisirFichier}
                  hidden
                />

              </label>


              <p className="file-help">
                Formats acceptés : JPG, PNG et PDF (10 Mo maximum)
              </p>


              {fichier && (

                <div className="selected-file">

                  <span>▤</span>

                  <div>
                    <strong>{fichier.name}</strong>

                    <small>
                      {(fichier.size / 1024).toFixed(1)} Ko
                    </small>
                  </div>

                </div>

              )}


              {apercu && (

                <img
                  className="invoice-preview"
                  src={apercu}
                  alt="Aperçu de la facture"
                />

              )}


              {fichier?.type === "application/pdf" && (

                <p className="file-help">
                  Votre fichier PDF est sélectionné.
                  Ses pages seront converties en images pour l'OCR.
                </p>

              )}


              <button
                className="primary-btn analyze-btn"
                onClick={lancerOCR}
                disabled={!fichier || chargement}
              >
                {chargement
                  ? "Analyse en cours..."
                  : "Analyser la facture "}
              </button>

            </div>

          </section>
        )}


        {/* ====================================== */}
        {/* RESULTAT OCR */}
        {/* ====================================== */}

        {page === "resultat" && (

          <section>

            <div className="page-heading">

              <div>
                <h1>Résultat de l'analyse OCR</h1>

                <p>
                  Informations extraites automatiquement de votre facture.
                </p>
              </div>

            </div>


            {!resultatOCR ? (

              <div className="content-card">

                <p>
                  Aucune analyse disponible. Veuillez importer une facture.
                </p>

                <button
                  className="primary-btn"
                  onClick={() => setPage("importer")}
                >
                  Importer une facture
                </button>

              </div>

            ) : (

              <>

                {/* INFORMATIONS GENERALES */}

                <div className="content-card">

                  <h3>Informations de la facture</h3>

                  <p className="result-description">
                    Vérifiez les informations extraites.
                    Vous pouvez les corriger manuellement.
                  </p>


                  <div className="fields-grid">

                    <Field
                      label="Numéro de facture"
                      name="numero_facture"
                      value={facture.numero_facture}
                      onChange={modifierChamp}
                    />

                    <Field
                      label="Fournisseur"
                      name="fournisseur"
                      value={facture.fournisseur}
                      onChange={modifierChamp}
                    />

                    <Field
                      label="Date"
                      name="date"
                      value={facture.date}
                      onChange={modifierChamp}
                    />

                    <Field
                      label="Client"
                      name="client"
                      value={facture.client}
                      onChange={modifierChamp}
                    />

                  </div>

                </div>


                {/* MONTANTS */}

                <div className="content-card">

                  <h3>Détails financiers</h3>

                  <div className="fields-grid">

                    <Field
                      label="Total HT"
                      name="total_ht"
                      value={facture.total_ht}
                      onChange={modifierChamp}
                    />

                    <Field
                      label="Total TVA"
                      name="total_tva"
                      value={facture.total_tva}
                      onChange={modifierChamp}
                    />

                    <Field
                      label="Total TTC"
                      name="total_ttc"
                      value={facture.total_ttc}
                      onChange={modifierChamp}
                    />

                  </div>

                </div>


                {/* VALIDATION */}

                <div className="content-card">

                  <h3>Validation de la facture</h3>

                  {resultatOCR.validation ? (

                    <>

                      <div
                        className={
                          resultatOCR.validation.valide
                            ? "validation-success"
                            : "validation-error"
                        }
                      >

                        {resultatOCR.validation.valide
                          ? "✓ Les contrôles effectués sont satisfaisants."
                          : "⚠ Des incohérences ont été détectées."}

                      </div>


                      {resultatOCR.validation.erreurs?.length > 0 && (

                        <div className="validation-messages">

                          <strong>Erreurs :</strong>

                          {resultatOCR.validation.erreurs.map(
                            (erreur, index) => (
                              <p key={index}>• {erreur}</p>
                            )
                          )}

                        </div>

                      )}


                      {resultatOCR.validation.alertes?.length > 0 && (

                        <div className="validation-messages">

                          <strong>Alertes :</strong>

                          {resultatOCR.validation.alertes.map(
                            (alerte, index) => (
                              <p key={index}>• {alerte}</p>
                            )
                          )}

                        </div>

                      )}

                    </>

                  ) : (

                    <p>
                      Informations de validation non disponibles.
                    </p>

                  )}

                </div>


                {/* LIGNES INCERTAINES */}

                {resultatOCR.lignes_incertaines?.length > 0 && (

                  <div className="content-card">

                    <h3>Lignes nécessitant une vérification</h3>

                    <p>
                      Certaines lignes ont un score de confiance inférieur à 80 %.
                    </p>

                    {resultatOCR.lignes_incertaines.map(
                      (ligne, index) => (

                        <div
                          className="uncertain-line"
                          key={index}
                        >

                          <span>{ligne.texte}</span>

                          <strong>
                            {(ligne.confiance * 100).toFixed(1)} %
                          </strong>

                        </div>

                      )
                    )}

                  </div>

                )}


                {/* TEXTE OCR */}

                <div className="content-card">

                  <details>

                    <summary className="ocr-summary">
                      Consulter le texte complet reconnu par PaddleOCR
                    </summary>

                    {texteOCR ? (

                      <pre className="ocr-result">
                        {texteOCR}
                      </pre>

                    ) : (

                      <p>Aucun texte reconnu.</p>

                    )}

                  </details>

                </div>


                {/* ACTIONS */}

                <div className="result-actions">

                  <button
                    className="secondary-btn"
                    onClick={() => {
                      setPage("importer");
                      setMessage("");
                    }}
                  >
                    Retour à l'importation
                  </button>


                  <button
                    className="primary-btn"
                    onClick={enregistrerFacture}
                    disabled={enregistrement}
                  >
                    {enregistrement
                      ? "Enregistrement..."
                      : "Enregistrer la facture"}
                  </button>

                </div>

              </>

            )}

          </section>
        )}


        {/* ====================================== */}
        {/* GESTION DES FACTURES */}
        {/* ====================================== */}

        {page === "factures" && (

          <section>

            <div className="page-heading">

              <div>

                <h1>Gestion des factures</h1>

                <p>
                  Consultez les factures analysées et enregistrées.
                </p>

              </div>


              <div className="result-actions">

                <button
                  className="secondary-btn"
                  onClick={lancerExportExcel}
                  disabled={chargementExcel || factures.length === 0}
                >
                  {chargementExcel
                    ? "Exportation..."
                    : "Exporter vers Excel"}
                </button>


                <button
                  className="secondary-btn"
                  onClick={telechargerExcel}
                >
                  Télécharger Excel
                </button>


                <button
                  className="primary-btn"
                  onClick={() => setPage("importer")}
                >
                  + Nouvelle facture
                </button>

              </div>

            </div>


            <div className="content-card table-card">

              <h3>Liste des factures</h3>


              <div className="table-wrapper">

                <table>

                  <thead>

                    <tr>
                      <th>Nom du fichier</th>
                      <th>Numéro</th>
                      <th>Fournisseur</th>
                      <th>Total TTC</th>
                      <th>Date d'importation</th>
                      <th>Statut</th>
                    </tr>

                  </thead>


                  <tbody>

                    {factures.length === 0 ? (

                      <tr>
                        <td colSpan="6" className="empty">
                          Aucune facture enregistrée pour le moment.
                        </td>
                      </tr>

                    ) : (

                      factures.map((f) => (

                        <tr key={f.id}>

                          <td>{f.nom_fichier || "—"}</td>

                          <td>{f.numero_facture || "—"}</td>

                          <td>{f.fournisseur || "—"}</td>

                          <td>{f.total_ttc || "—"}</td>

                          <td>{f.date_importation || "—"}</td>

                          <td>{f.statut || "Analysée"}</td>

                        </tr>

                      ))

                    )}

                  </tbody>

                </table>

              </div>

            </div>

          </section>
        )}

      </main>

    </div>
  );
}


// ==================================================
// COMPOSANT CHAMP MODIFIABLE
// ==================================================

function Field({ label, name, value, onChange }) {

  return (

    <div className="field">

      <label htmlFor={name}>
        {label}
      </label>

      <input
        id={name}
        name={name}
        value={value ?? ""}
        onChange={onChange}
        placeholder={`Saisir ${label.toLowerCase()}`}
      />

    </div>
  );
}


export default App;
