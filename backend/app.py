
import os
import sqlite3
from datetime import datetime

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
from openpyxl import Workbook, load_workbook

from ocr_service import analyser_facture
from extraction_service import extraire_champs
from validation_service import valider_facture
from posttraitement_service import nettoyer_lignes, verifier_confiance


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
EXPORT_FOLDER = os.path.join(BASE_DIR, "exports")

DB_FILE = os.path.join(BASE_DIR, "factures.db")
EXCEL_FILE = os.path.join(EXPORT_FOLDER, "factures.xlsx")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(EXPORT_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

EXTENSIONS_AUTORISEES = {"png", "jpg", "jpeg", "webp", "pdf"}


# --------------------------------------------------
# BASE DE DONNEES SQLITE
# --------------------------------------------------

def obtenir_connexion():
    connexion = sqlite3.connect(DB_FILE)
    connexion.row_factory = sqlite3.Row
    return connexion


def initialiser_base():
    connexion = obtenir_connexion()

    connexion.execute("""
        CREATE TABLE IF NOT EXISTS factures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_fichier TEXT,
            numero_facture TEXT,
            fournisseur TEXT,
            date TEXT,
            client TEXT,
            total_ht TEXT,
            total_tva TEXT,
            total_ttc TEXT,
            date_importation TEXT,
            statut TEXT,
            exporte_excel INTEGER DEFAULT 0
        )
    """)

    connexion.commit()
    connexion.close()


initialiser_base()


# --------------------------------------------------
# FONCTIONS UTILITAIRES
# --------------------------------------------------

def extension_autorisee(nom):
    return (
        "." in nom
        and nom.rsplit(".", 1)[1].lower() in EXTENSIONS_AUTORISEES
    )


def lire_factures():
    connexion = obtenir_connexion()

    lignes = connexion.execute("""
        SELECT id, nom_fichier, numero_facture, fournisseur,
               date, client, total_ht, total_tva, total_ttc,
               date_importation, statut
        FROM factures
        ORDER BY id DESC
    """).fetchall()

    connexion.close()

    return [dict(ligne) for ligne in lignes]


# --------------------------------------------------
# PAGE DE TEST
# --------------------------------------------------

@app.route("/", methods=["GET"])
def accueil():
    return jsonify({
        "success": True,
        "message": "API FactureScan opérationnelle"
    })


@app.route("/api/test", methods=["GET"])
def test():
    return jsonify({
        "success": True,
        "message": "Connexion avec le backend réussie"
    })


# --------------------------------------------------
# ANALYSE OCR
# --------------------------------------------------

@app.route("/api/ocr", methods=["POST"])
def effectuer_ocr():

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "Aucun fichier reçu."
        }), 400

    fichier = request.files["file"]

    if fichier.filename == "":
        return jsonify({
            "success": False,
            "message": "Veuillez sélectionner un fichier."
        }), 400

    if not extension_autorisee(fichier.filename):
        return jsonify({
            "success": False,
            "message": "Format de fichier non autorisé."
        }), 400

    nom_securise = secure_filename(fichier.filename)
    nom_unique = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{nom_securise}"
    chemin = os.path.join(UPLOAD_FOLDER, nom_unique)

    try:
        fichier.save(chemin)

        resultat = analyser_facture(chemin)

        texte_brut = resultat.get("texte_complet", "")
        lignes_brutes = resultat.get("lignes", [])
        pages = resultat.get("pages", [])

        lignes = nettoyer_lignes(lignes_brutes)

        texte_nettoye = "\n".join(
            ligne["texte"] for ligne in lignes
        )

        lignes_incertaines = verifier_confiance(
            lignes,
            seuil=0.80
        )

        champs = extraire_champs(texte_nettoye)
        validation = valider_facture(champs)

        return jsonify({
            "success": True,
            "message": "Analyse terminée.",
            "filename": nom_unique,
            "texte_brut": texte_brut,
            "texte_complet": texte_nettoye,
            "lignes": lignes,
            "nombre_lignes": len(lignes),
            "pages": pages,
            "champs": champs,
            "validation": validation,
            "lignes_incertaines": lignes_incertaines
        })

    except Exception as erreur:
        print("Erreur OCR :", repr(erreur))

        return jsonify({
            "success": False,
            "message": "Erreur pendant l'analyse OCR.",
            "erreur": str(erreur)
        }), 500


# --------------------------------------------------
# ENREGISTRER UNE FACTURE DANS SQLITE
# --------------------------------------------------

@app.route("/api/factures", methods=["POST"])
def enregistrer_facture():

    donnees = request.get_json(silent=True) or {}

    champs_obligatoires = [
        "numero_facture",
        "fournisseur",
        "date",
        "client",
        "total_ht",
        "total_tva",
        "total_ttc"
    ]

    # On accepte les champs vides si l'OCR ne les a pas détectés.
    # Le contrôle ici vérifie simplement que la requête est bien reçue.
    if not isinstance(donnees, dict):
        return jsonify({
            "success": False,
            "message": "Données invalides."
        }), 400

    try:
        connexion = obtenir_connexion()

        curseur = connexion.execute("""
            INSERT INTO factures (
                nom_fichier,
                numero_facture,
                fournisseur,
                date,
                client,
                total_ht,
                total_tva,
                total_ttc,
                date_importation,
                statut
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            donnees.get("nom_fichier", ""),
            donnees.get("numero_facture", ""),
            donnees.get("fournisseur", ""),
            donnees.get("date", ""),
            donnees.get("client", ""),
            str(donnees.get("total_ht", "")),
            str(donnees.get("total_tva", "")),
            str(donnees.get("total_ttc", "")),
            datetime.now().strftime("%d/%m/%Y %H:%M"),
            donnees.get("statut", "Analysée")
        ))

        connexion.commit()
        nouvel_id = curseur.lastrowid
        connexion.close()

        return jsonify({
            "success": True,
            "message": "Facture enregistrée définitivement.",
            "id": nouvel_id
        }), 201

    except Exception as erreur:
        print("Erreur sauvegarde :", repr(erreur))

        return jsonify({
            "success": False,
            "message": "Impossible d'enregistrer la facture.",
            "erreur": str(erreur)
        }), 500


# --------------------------------------------------
# RECUPERER TOUTES LES FACTURES
# --------------------------------------------------

@app.route("/api/factures", methods=["GET"])
def obtenir_factures():

    try:
        factures = lire_factures()

        return jsonify({
            "success": True,
            "factures": factures
        })

    except Exception as erreur:
        print("Erreur lecture :", repr(erreur))

        return jsonify({
            "success": False,
            "message": "Impossible de récupérer les factures."
        }), 500


# --------------------------------------------------
# EXPORTER LES NOUVELLES FACTURES VERS EXCEL
# --------------------------------------------------

@app.route("/api/export/excel", methods=["POST"])
def exporter_excel():

    try:
        connexion = obtenir_connexion()

        factures = connexion.execute("""
            SELECT *
            FROM factures
            WHERE exporte_excel = 0
            ORDER BY id ASC
        """).fetchall()

        if not factures:
            connexion.close()

            return jsonify({
                "success": True,
                "message": "Toutes les factures sont déjà exportées."
            })

        # Ouvrir le fichier existant ou en créer un nouveau
        if os.path.exists(EXCEL_FILE):
            classeur = load_workbook(EXCEL_FILE)
        else:
            classeur = Workbook()

        if "Factures" in classeur.sheetnames:
            feuille = classeur["Factures"]
        else:
            feuille = classeur.create_sheet("Factures")

        # Ajouter les en-têtes si la feuille est vide
        if feuille.max_row == 1 and feuille.cell(1, 1).value is None:
            feuille.append([
                "ID",
                "Nom du fichier",
                "Numéro facture",
                "Fournisseur",
                "Date facture",
                "Client",
                "Total HT",
                "Total TVA",
                "Total TTC",
                "Date d'importation",
                "Statut"
            ])

        ids_exportes = []

        for facture in factures:
            feuille.append([
                facture["id"],
                facture["nom_fichier"],
                facture["numero_facture"],
                facture["fournisseur"],
                facture["date"],
                facture["client"],
                facture["total_ht"],
                facture["total_tva"],
                facture["total_ttc"],
                facture["date_importation"],
                facture["statut"]
            ])

            ids_exportes.append(facture["id"])

        classeur.save(EXCEL_FILE)
        classeur.close()

        # Marquer les factures comme exportées pour éviter les doublons
        connexion.executemany(
            "UPDATE factures SET exporte_excel = 1 WHERE id = ?",
            [(identifiant,) for identifiant in ids_exportes]
        )

        connexion.commit()
        connexion.close()

        return jsonify({
            "success": True,
            "message": f"{len(ids_exportes)} facture(s) ajoutée(s) au fichier Excel.",
            "nombre_exporte": len(ids_exportes)
        })

    except Exception as erreur:
        print("Erreur Excel :", repr(erreur))

        return jsonify({
            "success": False,
            "message": "Erreur pendant l'export Excel.",
            "erreur": str(erreur)
        }), 500


# --------------------------------------------------
# TELECHARGER LE FICHIER EXCEL
# --------------------------------------------------

@app.route("/api/export/excel/telecharger", methods=["GET"])
def telecharger_excel():

    if not os.path.exists(EXCEL_FILE):
        return jsonify({
            "success": False,
            "message": "Le fichier Excel n'existe pas encore. Exportez d'abord vos factures."
        }), 404

    return send_file(
        EXCEL_FILE,
        as_attachment=True,
        download_name="factures.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# --------------------------------------------------
# LANCEMENT
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True, port=5000)
