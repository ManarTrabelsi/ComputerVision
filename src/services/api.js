
const API_URL = "http://127.0.0.1:5000";

// Analyser une facture
export async function analyserFacture(fichier) {
  const formData = new FormData();
  formData.append("file", fichier);

  const response = await fetch(`${API_URL}/api/ocr`, {
    method: "POST",
    body: formData,
  });

  const data = await response.json();

  if (!response.ok || !data.success) {
    throw new Error(data.message || "Erreur pendant l'analyse OCR");
  }

  return data;
}

// Enregistrer une facture dans SQLite
export async function sauvegarderFacture(facture) {
  const response = await fetch(`${API_URL}/api/factures`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(facture),
  });

  const data = await response.json();

  if (!response.ok || !data.success) {
    throw new Error(data.message || "Erreur d'enregistrement");
  }

  return data;
}

// Récupérer toutes les factures depuis SQLite
export async function obtenirFactures() {
  const response = await fetch(`${API_URL}/api/factures`);

  const data = await response.json();

  if (!response.ok || !data.success) {
    throw new Error(data.message || "Erreur de récupération");
  }

  return data;
}

// Exporter les factures vers Excel
export async function exporterExcel() {
  const response = await fetch(`${API_URL}/api/export/excel`, {
    method: "POST",
  });

  const data = await response.json();

  if (!response.ok || !data.success) {
    throw new Error(data.message || "Erreur d'export Excel");
  }

  return data;
}

// URL de téléchargement du fichier Excel
export function obtenirLienExcel() {
  return `${API_URL}/api/export/excel/telecharger`;
}
