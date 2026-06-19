"""
=============================================================================
  FastFood POS - Application Web
  Serveur Flask : accessible depuis PC, téléphone, tablette
  sur le même réseau WiFi via http://IP_DU_PC:5000
=============================================================================
  pip install flask
  python app.py
=============================================================================
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory, send_file, make_response, Response
import json, os, hashlib, datetime, uuid, threading, time, io

app = Flask(__name__)
# Clé secrète aléatoire à chaque démarrage = sessions invalidées au redémarrage
import secrets
app.secret_key = secrets.token_hex(32)

def _get_ip_locale():
    """Retourne l'adresse IP locale de ce PC sur le réseau WiFi, pour
    que les QR codes et liens générés soient utilisables depuis un
    téléphone sur le même réseau. Utilise un connect UDP factice vers
    Google DNS pour détecter l'interface réseau active — aucun paquet
    n'est réellement envoyé, c'est juste un moyen de lire l'IP."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

_IP_LOCALE = _get_ip_locale()

@app.context_processor
def inject_globals():
    """Injecte automatiquement l'URL de base (avec l'IP réseau, pas
    localhost) dans tous les templates Jinja2. Cela garantit que les
    QR codes et liens générés fonctionnent depuis un téléphone sur le
    même réseau WiFi, pas seulement depuis le PC local."""
    return {
        "url_base_reseau": f"http://{_IP_LOCALE}:5000",
        "ip_locale": _IP_LOCALE,
    }

# Retourner JSON pour toutes les erreurs API (évite SyntaxError côté client)
@app.errorhandler(404)
def err404(e):
    from flask import request as req
    if req.path.startswith('/api/'):
        return jsonify({"ok":False,"msg":"Route non trouvée","error":404}), 404
    return str(e), 404

@app.errorhandler(500)
def err500(e):
    from flask import request as req
    if req.path.startswith('/api/'):
        return jsonify({"ok":False,"msg":str(e),"error":500}), 500
    return str(e), 500
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# =============================================================================
#  FICHIERS DE DONNÉES
# =============================================================================
FICHIER_DONNEES    = "pos_data.json"
FICHIER_LICENCE    = "pos_licence.json"
FICHIER_BRANDING   = "pos_branding.json"
DOSSIER_IMAGES     = os.path.join("static", "images_produits")
DOSSIER_SAUVEGARDES = "sauvegardes_donnees"
os.makedirs(DOSSIER_IMAGES, exist_ok=True)
os.makedirs(DOSSIER_SAUVEGARDES, exist_ok=True)

SUPER_ADMIN_LOGIN = "superadmin"
SUPER_ADMIN_MDP   = hashlib.sha256("4496806".encode()).hexdigest()  # Code Super Admin : 4496806
SEUIL_ALERTE      = 5
TVA               = 0.0   # Pas de TVA (retiré selon demande)

# =============================================================================
#  UTILITAIRES
# =============================================================================
def _hacher(mdp):
    return hashlib.sha256(mdp.encode()).hexdigest()

def charger_donnees():
    CATALOGUE_DEMO = {
        "Épicerie": [
            {"nom":"Farine Belle Vue 1kg",        "prix":7.50, "prix_achat":5.50,"stock":80,"couleur":"#D7CCC8","code_barre":"EP001","tailles":[],"image":""},
            {"nom":"Sucre Cristal 1kg",           "prix":8.00, "prix_achat":6.00,"stock":90,"couleur":"#FFFFFF","code_barre":"EP002","tailles":[],"image":""},
            {"nom":"Huile Lesieur 1L",            "prix":18.50,"prix_achat":15.00,"stock":60,"couleur":"#FBC02D","code_barre":"EP003","tailles":[],"image":""},
            {"nom":"Riz Basmati 1kg",             "prix":17.00,"prix_achat":13.00,"stock":50,"couleur":"#FFF8E1","code_barre":"EP004","tailles":[],"image":""},
            {"nom":"Pâtes Coquillettes 500g",     "prix":6.50, "prix_achat":4.50,"stock":70,"couleur":"#F9A825","code_barre":"EP005","tailles":[],"image":""},
            {"nom":"Couscous Moyen 1kg",          "prix":12.00,"prix_achat":9.00,"stock":45,"couleur":"#FBE9A7","code_barre":"EP006","tailles":[],"image":""},
            {"nom":"Lentilles 500g",              "prix":9.00, "prix_achat":6.50,"stock":40,"couleur":"#827717","code_barre":"EP007","tailles":[],"image":""},
            {"nom":"Pois Chiches 500g",           "prix":8.50, "prix_achat":6.00,"stock":40,"couleur":"#FBC02D","code_barre":"EP008","tailles":[],"image":""},
            {"nom":"Thé Sultan 25 sachets",       "prix":15.00,"prix_achat":11.00,"stock":55,"couleur":"#2E7D32","code_barre":"EP009","tailles":[],"image":""},
            {"nom":"Café Moulu 250g",             "prix":28.00,"prix_achat":20.00,"stock":35,"couleur":"#4E342E","code_barre":"EP010","tailles":[],"image":""},
            {"nom":"Confiture Aicha 430g",        "prix":19.00,"prix_achat":14.00,"stock":30,"couleur":"#C62828","code_barre":"EP011","tailles":[{"nom":"Fraise","prix":19},{"nom":"Abricot","prix":19},{"nom":"Figue","prix":21}],"image":""},
            {"nom":"Miel Naturel 500g",           "prix":45.00,"prix_achat":32.00,"stock":20,"couleur":"#F9A825","code_barre":"EP012","tailles":[],"image":""},
            {"nom":"Sel Fin 1kg",                 "prix":4.00, "prix_achat":2.50,"stock":100,"couleur":"#ECEFF1","code_barre":"EP013","tailles":[],"image":""},
            {"nom":"Tomate Concentrée 400g",      "prix":9.50, "prix_achat":7.00,"stock":65,"couleur":"#D32F2F","code_barre":"EP014","tailles":[],"image":""},
            {"nom":"Olives Vertes 500g",          "prix":22.00,"prix_achat":16.00,"stock":35,"couleur":"#558B2F","code_barre":"EP015","tailles":[],"image":""},
            {"nom":"Vinaigre 1L",                 "prix":6.00, "prix_achat":4.00,"stock":40,"couleur":"#F4FF81","code_barre":"EP016","tailles":[],"image":""},
            {"nom":"Levure Boulangère 11g x4",    "prix":5.50, "prix_achat":3.80,"stock":50,"couleur":"#FFF3E0","code_barre":"EP017","tailles":[],"image":""},
            {"nom":"Chocolat en Poudre 400g",     "prix":24.00,"prix_achat":17.00,"stock":30,"couleur":"#5D4037","code_barre":"EP018","tailles":[],"image":""},
        ],
        "Boissons": [
            {"nom":"Eau Sidi Ali 1.5L",           "prix":6.00, "prix_achat":4.00,"stock":120,"couleur":"#0288D1","code_barre":"BO001","tailles":[],"image":""},
            {"nom":"Eau Aïn Saiss 1.5L",          "prix":6.50, "prix_achat":4.30,"stock":100,"couleur":"#0277BD","code_barre":"BO002","tailles":[],"image":""},
            {"nom":"Coca-Cola 1L",                "prix":9.00, "prix_achat":6.50,"stock":90,"couleur":"#C62828","code_barre":"BO003","tailles":[{"nom":"33cl","prix":6},{"nom":"1L","prix":9},{"nom":"2L","prix":14}],"image":""},
            {"nom":"Sprite 1L",                   "prix":9.00, "prix_achat":6.50,"stock":80,"couleur":"#558B2F","code_barre":"BO004","tailles":[{"nom":"33cl","prix":6},{"nom":"1L","prix":9}],"image":""},
            {"nom":"Hawai Orange 1L",             "prix":8.50, "prix_achat":6.00,"stock":75,"couleur":"#F57F17","code_barre":"BO005","tailles":[],"image":""},
            {"nom":"Jus Marrakech 1L",            "prix":12.00,"prix_achat":8.50,"stock":60,"couleur":"#EF6C00","code_barre":"BO006","tailles":[{"nom":"Orange","prix":12},{"nom":"Pomme","prix":12},{"nom":"Multifruits","prix":13}],"image":""},
            {"nom":"Lait Centrale 1L",            "prix":8.00, "prix_achat":6.00,"stock":100,"couleur":"#F5F5F5","code_barre":"BO007","tailles":[{"nom":"Demi-écrémé","prix":8},{"nom":"Entier","prix":8.5}],"image":""},
            {"nom":"Sidi Ali Citron 1.5L",        "prix":7.00, "prix_achat":4.80,"stock":50,"couleur":"#AFB42B","code_barre":"BO008","tailles":[],"image":""},
            {"nom":"Boga Cidre 1.5L",             "prix":11.00,"prix_achat":8.00,"stock":40,"couleur":"#FBC02D","code_barre":"BO009","tailles":[],"image":""},
            {"nom":"Red Bull 25cl",               "prix":15.00,"prix_achat":11.00,"stock":45,"couleur":"#1565C0","code_barre":"BO010","tailles":[],"image":""},
        ],
        "Produits Laitiers": [
            {"nom":"Yaourt Danone Nature x4",     "prix":12.00,"prix_achat":9.00,"stock":60,"couleur":"#F5F5F5","code_barre":"PL001","tailles":[],"image":""},
            {"nom":"Yaourt Activia x4",           "prix":15.00,"prix_achat":11.00,"stock":55,"couleur":"#1565C0","code_barre":"PL002","tailles":[],"image":""},
            {"nom":"Fromage La Vache Qui Rit x12","prix":22.00,"prix_achat":17.00,"stock":40,"couleur":"#E53935","code_barre":"PL003","tailles":[],"image":""},
            {"nom":"Fromage Picon 8 portions",    "prix":28.00,"prix_achat":21.00,"stock":35,"couleur":"#FBC02D","code_barre":"PL004","tailles":[],"image":""},
            {"nom":"Beurre Président 250g",       "prix":35.00,"prix_achat":27.00,"stock":30,"couleur":"#FFF9C4","code_barre":"PL005","tailles":[],"image":""},
            {"nom":"Crème Fraîche Centrale 200g", "prix":11.00,"prix_achat":8.00,"stock":35,"couleur":"#FAFAFA","code_barre":"PL006","tailles":[],"image":""},
            {"nom":"Lben Centrale 1L",            "prix":7.00, "prix_achat":5.00,"stock":50,"couleur":"#FFFFFF","code_barre":"PL007","tailles":[],"image":""},
            {"nom":"Raibi Jamila 4x100g",         "prix":10.00,"prix_achat":7.00,"stock":45,"couleur":"#F9A825","code_barre":"PL008","tailles":[{"nom":"Fraise","prix":10},{"nom":"Vanille","prix":10},{"nom":"Nature","prix":9}],"image":""},
            {"nom":"Œufs (plateau de 30)",        "prix":48.00,"prix_achat":38.00,"stock":25,"couleur":"#FFE082","code_barre":"PL009","tailles":[],"image":""},
        ],
        "Boulangerie & Pâtisserie": [
            {"nom":"Pain Complet",                "prix":3.50, "prix_achat":2.00,"stock":60,"couleur":"#A1887F","code_barre":"BP001","tailles":[],"image":""},
            {"nom":"Pain Baguette",               "prix":1.50, "prix_achat":0.80,"stock":100,"couleur":"#D7CCC8","code_barre":"BP002","tailles":[],"image":""},
            {"nom":"Croissant",                   "prix":4.00, "prix_achat":2.20,"stock":50,"couleur":"#F57F17","code_barre":"BP003","tailles":[],"image":""},
            {"nom":"Pain au Chocolat",            "prix":4.50, "prix_achat":2.50,"stock":45,"couleur":"#5D4037","code_barre":"BP004","tailles":[],"image":""},
            {"nom":"Msemen (sachet de 6)",        "prix":15.00,"prix_achat":10.00,"stock":30,"couleur":"#FFB74D","code_barre":"BP005","tailles":[],"image":""},
            {"nom":"Biscuits Bahlsen",            "prix":18.00,"prix_achat":13.00,"stock":40,"couleur":"#8D6E63","code_barre":"BP006","tailles":[],"image":""},
            {"nom":"Gâteau Bimo (lot)",           "prix":12.00,"prix_achat":8.50,"stock":50,"couleur":"#FFCC80","code_barre":"BP007","tailles":[],"image":""},
        ],
        "Surgelés": [
            {"nom":"Frites Surgelées 1kg",        "prix":22.00,"prix_achat":16.00,"stock":40,"couleur":"#FBC02D","code_barre":"SU001","tailles":[],"image":""},
            {"nom":"Nuggets Poulet 500g",         "prix":35.00,"prix_achat":26.00,"stock":30,"couleur":"#F9A825","code_barre":"SU002","tailles":[],"image":""},
            {"nom":"Légumes Mélangés 1kg",        "prix":18.00,"prix_achat":13.00,"stock":35,"couleur":"#558B2F","code_barre":"SU003","tailles":[],"image":""},
            {"nom":"Pizza Surgelée Margherita",   "prix":38.00,"prix_achat":28.00,"stock":25,"couleur":"#C62828","code_barre":"SU004","tailles":[],"image":""},
            {"nom":"Glace Vanille 1L",            "prix":32.00,"prix_achat":23.00,"stock":25,"couleur":"#FFF8E1","code_barre":"SU005","tailles":[{"nom":"Vanille","prix":32},{"nom":"Chocolat","prix":32},{"nom":"Fraise","prix":33}],"image":""},
            {"nom":"Crevettes Surgelées 500g",    "prix":55.00,"prix_achat":42.00,"stock":18,"couleur":"#EF6C00","code_barre":"SU006","tailles":[],"image":""},
        ],
        "Hygiène & Beauté": [
            {"nom":"Savon Lux 4x90g",             "prix":18.00,"prix_achat":13.00,"stock":50,"couleur":"#F8BBD0","code_barre":"HY001","tailles":[],"image":""},
            {"nom":"Shampooing Gliss 400ml",      "prix":35.00,"prix_achat":26.00,"stock":35,"couleur":"#1565C0","code_barre":"HY002","tailles":[],"image":""},
            {"nom":"Dentifrice Signal 100ml",     "prix":17.00,"prix_achat":12.00,"stock":45,"couleur":"#00ACC1","code_barre":"HY003","tailles":[],"image":""},
            {"nom":"Déodorant Nivea Spray",       "prix":32.00,"prix_achat":23.00,"stock":40,"couleur":"#42A5F5","code_barre":"HY004","tailles":[],"image":""},
            {"nom":"Papier Toilette x6",          "prix":22.00,"prix_achat":16.00,"stock":60,"couleur":"#FFFFFF","code_barre":"HY005","tailles":[],"image":""},
            {"nom":"Mouchoirs en Boîte",          "prix":8.00, "prix_achat":5.50,"stock":55,"couleur":"#E1F5FE","code_barre":"HY006","tailles":[],"image":""},
            {"nom":"Rasoirs Jetables x5",         "prix":25.00,"prix_achat":18.00,"stock":30,"couleur":"#B0BEC5","code_barre":"HY007","tailles":[],"image":""},
            {"nom":"Couches Bébé Taille 3 x36",   "prix":75.00,"prix_achat":58.00,"stock":20,"couleur":"#FFE0B2","code_barre":"HY008","tailles":[],"image":""},
            {"nom":"Lingettes Bébé x80",          "prix":18.00,"prix_achat":13.00,"stock":35,"couleur":"#E8F5E9","code_barre":"HY009","tailles":[],"image":""},
        ],
        "Entretien & Maison": [
            {"nom":"Liquide Vaisselle Paic 1L",   "prix":12.00,"prix_achat":8.50,"stock":50,"couleur":"#43A047","code_barre":"EN001","tailles":[],"image":""},
            {"nom":"Lessive Ariel 3kg",           "prix":75.00,"prix_achat":58.00,"stock":35,"couleur":"#1565C0","code_barre":"EN002","tailles":[],"image":""},
            {"nom":"Eau de Javel 1L",             "prix":8.50, "prix_achat":5.50,"stock":45,"couleur":"#FFFFFF","code_barre":"EN003","tailles":[],"image":""},
            {"nom":"Nettoyant Sol Ajax 1L",       "prix":15.00,"prix_achat":10.50,"stock":40,"couleur":"#0288D1","code_barre":"EN004","tailles":[],"image":""},
            {"nom":"Éponges x5",                  "prix":7.00, "prix_achat":4.50,"stock":60,"couleur":"#FFEB3B","code_barre":"EN005","tailles":[],"image":""},
            {"nom":"Sacs Poubelle 50L x20",       "prix":14.00,"prix_achat":9.50,"stock":50,"couleur":"#212121","code_barre":"EN006","tailles":[],"image":""},
            {"nom":"Adoucissant Câline 1L",       "prix":28.00,"prix_achat":20.00,"stock":30,"couleur":"#CE93D8","code_barre":"EN007","tailles":[],"image":""},
            {"nom":"Insecticide Spray",           "prix":32.00,"prix_achat":23.00,"stock":25,"couleur":"#FF7043","code_barre":"EN008","tailles":[],"image":""},
        ],
        "Fruits & Légumes": [
            {"nom":"Tomates (kg)",                "prix":7.00, "prix_achat":4.50,"stock":60,"couleur":"#E53935","code_barre":"FL001","tailles":[],"image":""},
            {"nom":"Pommes de Terre (kg)",        "prix":6.00, "prix_achat":4.00,"stock":80,"couleur":"#D7CCC8","code_barre":"FL002","tailles":[],"image":""},
            {"nom":"Oignons (kg)",                "prix":5.00, "prix_achat":3.20,"stock":70,"couleur":"#FBE9E7","code_barre":"FL003","tailles":[],"image":""},
            {"nom":"Carottes (kg)",               "prix":6.50, "prix_achat":4.20,"stock":50,"couleur":"#FB8C00","code_barre":"FL004","tailles":[],"image":""},
            {"nom":"Pommes Golden (kg)",          "prix":14.00,"prix_achat":10.00,"stock":40,"couleur":"#C0CA33","code_barre":"FL005","tailles":[],"image":""},
            {"nom":"Bananes (kg)",                "prix":12.00,"prix_achat":8.50,"stock":45,"couleur":"#FBC02D","code_barre":"FL006","tailles":[],"image":""},
            {"nom":"Oranges (kg)",                "prix":8.00, "prix_achat":5.50,"stock":55,"couleur":"#FB8C00","code_barre":"FL007","tailles":[],"image":""},
            {"nom":"Citrons (kg)",                "prix":10.00,"prix_achat":7.00,"stock":40,"couleur":"#FDD835","code_barre":"FL008","tailles":[],"image":""},
            {"nom":"Courgettes (kg)",             "prix":7.00, "prix_achat":4.50,"stock":35,"couleur":"#7CB342","code_barre":"FL009","tailles":[],"image":""},
            {"nom":"Salade (pièce)",              "prix":4.00, "prix_achat":2.50,"stock":30,"couleur":"#8BC34A","code_barre":"FL010","tailles":[],"image":""},
        ],
        "Viandes & Volailles": [
            {"nom":"Poulet Entier (kg)",          "prix":35.00,"prix_achat":28.00,"stock":25,"couleur":"#FFCC80","code_barre":"VV001","tailles":[],"image":""},
            {"nom":"Escalope de Poulet (kg)",     "prix":55.00,"prix_achat":44.00,"stock":20,"couleur":"#FFE0B2","code_barre":"VV002","tailles":[],"image":""},
            {"nom":"Viande Hachée Bœuf (kg)",     "prix":95.00,"prix_achat":78.00,"stock":18,"couleur":"#D32F2F","code_barre":"VV003","tailles":[],"image":""},
            {"nom":"Merguez (kg)",                "prix":75.00,"prix_achat":60.00,"stock":20,"couleur":"#C62828","code_barre":"VV004","tailles":[],"image":""},
            {"nom":"Dinde Escalope (kg)",         "prix":60.00,"prix_achat":48.00,"stock":15,"couleur":"#FFCDD2","code_barre":"VV005","tailles":[],"image":""},
            {"nom":"Côtelettes Agneau (kg)",      "prix":120.00,"prix_achat":98.00,"stock":12,"couleur":"#B71C1C","code_barre":"VV006","tailles":[],"image":""},
        ],
    }
    defaut = {
        "catalogue":    CATALOGUE_DEMO,
        "utilisateurs": {
            "gerant":  {"role":"gerant",  "mdp":_hacher("1234"), "nom":"Ahmed Rady"},
            "vendeur": {"role":"vendeur", "mdp":_hacher("0000"), "nom":"Fatima Zahra"},
            "cuisine": {"role":"cuisine", "mdp":_hacher("1111"), "nom":"Cuisine"},
            "livreur1": {"role":"livreur", "mdp":_hacher("3333"), "nom":"Livreur Démo"},
        },
        "imprimantes":   [
            {"id":"imp1","nom":"Imprimante Caisse","type":"client","adresse":"192.168.1.100","port":9100,"actif":True,"categories":[],"description":"Ticket client"},
        ],
        "config_ticket": {
            # Infos commerce
            "nom_commerce":     "FastFood POS",
            "slogan":           "",
            "adresse":          "",
            "ville":            "",
            "telephone":        "",
            "email":            "",
            "site_web":         "",
            "ice":              "",          # ICE Maroc
            "rc":               "",          # Registre commerce
            # Ticket thermique
            "message_haut":     "",          # Message en haut du ticket
            "message_bas":      "Merci pour votre visite ! 😊",
            "format_ticket":    "80mm",      # 58mm / 80mm
            "largeur_ticket":   42,
            "afficher_logo":    True,
            "afficher_date":    True,
            "afficher_serveur": True,
            "afficher_separateur": True,     # Ligne de séparation
            "afficher_notes_cuisine": True,  # Notes cuisine sur le ticket
            # Bon de cuisine (ticket imprimé en cuisine)
            "cuisine_titre":          "BON DE CUISINE",  # Texte d'en-tête du bon
            "cuisine_afficher_commerce": False,  # Afficher le nom du commerce
            "cuisine_afficher_table":    True,   # Afficher le numéro de table
            "cuisine_afficher_id":       False,  # Afficher le n° de commande
            # Facture A4/A5
            "facture_titre":    "FACTURE / REÇU",
            "facture_conditions": "Paiement à réception.",
            "facture_rib":      "",
            "afficher_logo_facture": True,
            "afficher_tva":     False,
            "taux_tva":         20,
        },
        "journal":       [],
        "achats":        [],
        "fournisseurs":  [],
        "clients":       [],
        "mouvements_caisse": [],
        "cheques_fournisseurs": [],
        # ---- Module Livreurs ----
        "livreurs_stock":     {},  # {login: [{nom, qte, prix}]} — stock camionnette (suivi/inventaire)
        "livreurs_soldes":    {},  # {login: montant_du} — ce que chaque livreur doit remettre au gérant
        "livreurs_positions": {},  # {login: {lat, lng, heure, date}}
        "livreurs_tournee":   {},  # {login: [ventes du livreur, suivi personnel uniquement]}
        "bons_commande":      [],  # bons de commande créés par les livreurs pour leurs clients
    }
    if os.path.exists(FICHIER_DONNEES):
        try:
            with open(FICHIER_DONNEES, "r", encoding="utf-8") as f:
                data = json.load(f)
            defaut.update(data)
            # Migration : ajouter les nouvelles clés config_ticket si absentes
            ct = defaut.setdefault("config_ticket", {})
            ct.setdefault("cuisine_titre", "BON DE CUISINE")
            ct.setdefault("cuisine_afficher_commerce", False)
            ct.setdefault("cuisine_afficher_table", True)
            ct.setdefault("cuisine_afficher_id", False)
            for cat in defaut["catalogue"].values():
                for p in cat:
                    p.setdefault("stock", 10)
                    p.setdefault("image", "")
                    p.setdefault("code_barre", "")
                    p.setdefault("tailles", [])
                    p.setdefault("prix_achat", 0.0)
            # Migration : ajouter compte cuisine si absent
            if not any(u.get("role")=="cuisine" for u in defaut["utilisateurs"].values()):
                defaut["utilisateurs"]["cuisine"] = {
                    "role":"cuisine", "mdp":_hacher("1111"), "nom":"Cuisine"
                }
                sauvegarder_donnees(defaut)
            # Migration : ajouter ingredients si absent
            defaut.setdefault("ingredients", [])
            # Migration : ajouter clients (fidélité / crédit) si absent
            defaut.setdefault("clients", [])
            # Migration : ajouter mouvements_caisse si absent
            defaut.setdefault("mouvements_caisse", [])
            # Migration : ajouter cheques_fournisseurs si absent
            defaut.setdefault("cheques_fournisseurs", [])
            # Migration : module livreurs
            defaut.setdefault("livreurs_stock", {})
            defaut.setdefault("livreurs_soldes", {})
            defaut.setdefault("livreurs_positions", {})
            defaut.setdefault("livreurs_tournee", {})
            defaut.setdefault("bons_commande", [])
            # Migration : ajouter un id à chaque fournisseur si absent
            _fourn_modifies = False
            for f in defaut.get("fournisseurs", []):
                if "id" not in f:
                    f["id"] = str(uuid.uuid4())[:8]
                    _fourn_modifies = True
            if _fourn_modifies:
                sauvegarder_donnees(defaut)
            for cat in defaut["catalogue"].values():
                for p in cat:
                    p.setdefault("recette", [])  # [{ingredient_id, quantite, unite}]
                    p.setdefault("allergenes", [])
            for ing in defaut.get("ingredients", []):
                ing.setdefault("allergenes", [])
        except Exception:
            pass
    return defaut

def sauvegarder_donnees(data):
    with open(FICHIER_DONNEES, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# =============================================================================
#  SAUVEGARDE / RESTAURATION (sécurité des données)
# =============================================================================
MAX_SAUVEGARDES_AUTO = 30  # on garde au maximum les 30 dernières sauvegardes automatiques

def creer_sauvegarde(raison="manuelle"):
    """Copie l'état actuel de pos_data.json (+ branding) dans le dossier
    de sauvegardes, avec horodatage. Ne modifie jamais le fichier
    original — copie en lecture seule, donc sans risque. Retourne le nom
    du fichier de sauvegarde créé, ou None si pos_data.json n'existe pas
    encore (première utilisation, rien à sauvegarder)."""
    if not os.path.exists(FICHIER_DONNEES):
        return None
    horodatage = datetime.datetime.now().strftime("%Y-%m-%d_%Hh%Mm%S")
    nom_fichier = f"sauvegarde_{horodatage}_{raison}.json"
    chemin = os.path.join(DOSSIER_SAUVEGARDES, nom_fichier)
    try:
        with open(FICHIER_DONNEES, "r", encoding="utf-8") as f_source:
            contenu = f_source.read()
        with open(chemin, "w", encoding="utf-8") as f_dest:
            f_dest.write(contenu)
        # Inclure le branding dans la même sauvegarde (sous-clé séparée),
        # pour restaurer aussi le nom/logo du commerce si besoin.
        if os.path.exists(FICHIER_BRANDING):
            with open(FICHIER_BRANDING, "r", encoding="utf-8") as f:
                branding_contenu = f.read()
            with open(chemin + ".branding", "w", encoding="utf-8") as f:
                f.write(branding_contenu)
        _purger_vieilles_sauvegardes()
        return nom_fichier
    except Exception as e:
        print(f"⚠️ Erreur lors de la création de la sauvegarde : {e}")
        return None

def _purger_vieilles_sauvegardes():
    """Garde uniquement les MAX_SAUVEGARDES_AUTO sauvegardes automatiques
    les plus récentes (évite de remplir le disque indéfiniment). Les
    sauvegardes manuelles (raison='manuelle') ne sont JAMAIS supprimées
    automatiquement — seul un Super Admin peut les effacer."""
    try:
        fichiers = [f for f in os.listdir(DOSSIER_SAUVEGARDES)
                    if f.startswith("sauvegarde_") and f.endswith(".json") and "_auto" in f]
        fichiers.sort(reverse=True)  # plus récent en premier (horodatage dans le nom)
        for vieux in fichiers[MAX_SAUVEGARDES_AUTO:]:
            try:
                os.remove(os.path.join(DOSSIER_SAUVEGARDES, vieux))
                chemin_branding = os.path.join(DOSSIER_SAUVEGARDES, vieux + ".branding")
                if os.path.exists(chemin_branding):
                    os.remove(chemin_branding)
            except Exception:
                pass
    except Exception:
        pass

def lister_sauvegardes():
    """Retourne la liste des sauvegardes disponibles, triées de la plus
    récente à la plus ancienne, avec leur taille et la raison de
    création (auto quotidienne, fermeture du serveur, ou manuelle)."""
    if not os.path.exists(DOSSIER_SAUVEGARDES):
        return []
    resultats = []
    for nom in os.listdir(DOSSIER_SAUVEGARDES):
        if nom.startswith("sauvegarde_") and nom.endswith(".json"):
            chemin = os.path.join(DOSSIER_SAUVEGARDES, nom)
            try:
                taille_ko = round(os.path.getsize(chemin) / 1024, 1)
                resultats.append({"nom": nom, "taille_ko": taille_ko})
            except Exception:
                pass
    resultats.sort(key=lambda x: x["nom"], reverse=True)
    return resultats

def restaurer_sauvegarde(nom_fichier):
    """Remplace pos_data.json (et le branding s'il existe) par le contenu
    d'une sauvegarde choisie. Crée d'abord une sauvegarde de sécurité de
    l'état ACTUEL avant d'écraser quoi que ce soit, pour pouvoir annuler
    une restauration en cas d'erreur de choix."""
    chemin = os.path.join(DOSSIER_SAUVEGARDES, nom_fichier)
    if not os.path.exists(chemin) or ".." in nom_fichier or "/" in nom_fichier or "\\" in nom_fichier:
        return False, "Sauvegarde introuvable ou nom invalide."
    try:
        # Sécurité : sauvegarder l'état actuel avant de le remplacer
        creer_sauvegarde(raison="avant_restauration")

        with open(chemin, "r", encoding="utf-8") as f:
            contenu = f.read()
        json.loads(contenu)  # vérifie que c'est un JSON valide avant d'écraser
        with open(FICHIER_DONNEES, "w", encoding="utf-8") as f:
            f.write(contenu)

        chemin_branding = chemin + ".branding"
        if os.path.exists(chemin_branding):
            with open(chemin_branding, "r", encoding="utf-8") as f:
                branding_contenu = f.read()
            with open(FICHIER_BRANDING, "w", encoding="utf-8") as f:
                f.write(branding_contenu)
        return True, "Restauration effectuée avec succès."
    except json.JSONDecodeError:
        return False, "Le fichier de sauvegarde est corrompu (JSON invalide)."
    except Exception as e:
        return False, f"Erreur lors de la restauration : {e}"

def charger_branding():
    defaut = {"nom_app":"FastFood POS","slogan":"Système de Caisse v3.0",
              "emoji":"🍕","couleur_en_tete":"#1A237E"}
    if os.path.exists(FICHIER_BRANDING):
        try:
            with open(FICHIER_BRANDING,"r",encoding="utf-8") as f:
                defaut.update(json.load(f))
        except Exception: pass
    return defaut

def charger_licence():
    defaut = {"actif":True,"date_expiration":"2099-12-31","client":"Demo","note":""}
    if os.path.exists(FICHIER_LICENCE):
        try:
            with open(FICHIER_LICENCE,"r",encoding="utf-8") as f:
                defaut.update(json.load(f))
        except Exception: pass
    return defaut

def verifier_licence():
    ab = charger_licence()
    if not ab.get("actif", True):
        return False, 0, "Abonnement désactivé."
    try:
        exp   = datetime.datetime.strptime(ab["date_expiration"],"%Y-%m-%d").date()
        today = datetime.date.today()
        jours = (exp - today).days
        if jours < 0:  return False, jours, f"Abonnement expiré depuis {-jours} jour(s)."
        if jours <= 7: return True,  jours, f"⚠ Expire dans {jours} jour(s) !"
        return True, jours, f"Valide — {jours} jour(s) restants."
    except Exception:
        return True, 9999, "Illimité."

def trouver_produit(data, nom):
    for cat, liste in data["catalogue"].items():
        for i, p in enumerate(liste):
            if p["nom"] == nom:
                return cat, i, p
    return None, None, None

# Liste de référence des allergènes courants, utilisée pour proposer des
# cases à cocher cohérentes dans l'interface gérant (norme européenne des
# 14 allergènes à déclaration obligatoire, adaptée en français).
ALLERGENES_REFERENCE = [
    "Gluten", "Crustacés", "Œufs", "Poisson", "Arachides", "Soja", "Lait",
    "Fruits à coque", "Céleri", "Moutarde", "Sésame", "Sulfites", "Lupin", "Mollusques",
]

def calculer_allergenes_produit(produit, ingredients_liste):
    """Calcule la liste fusionnée des allergènes d'un produit : ceux
    déclarés manuellement sur le produit (utile en épicerie, sans
    recette détaillée) + ceux dérivés des ingrédients de sa recette
    (utile en restauration, où le plat est composé d'ingrédients déjà
    documentés). Le résultat est trié et dédupliqué, donc cohérent même
    si le même allergène est déclaré des deux côtés."""
    trouves = set(produit.get("allergenes", []) or [])
    ingredients_par_id = {ing["id"]: ing for ing in ingredients_liste}
    for ligne_recette in produit.get("recette", []) or []:
        ing = ingredients_par_id.get(ligne_recette.get("ingredient_id"))
        if ing:
            trouves.update(ing.get("allergenes", []) or [])
    return sorted(trouves)

MODES_PAIEMENT_LABELS = {
    "especes": "Espèces",
    "tpe":     "TPE/Carte",
    "mixte":   "Mixte",
    "cheque":  "Chèque",
    "credit":  "Crédit",
    "table":   "Table",
}

def _repartition_modes(ventes):
    """Calcule le total encaissé par mode de paiement pour une liste de ventes.

    Pour le mode 'mixte', le montant espèces et le montant TPE sont répartis
    chacun dans leur catégorie respective (afin que la somme des modes
    corresponde toujours au total général)."""
    rep = {"especes": 0.0, "tpe": 0.0, "cheque": 0.0, "credit": 0.0}
    for v in ventes:
        mp = v.get("mode_paiement", "especes")
        if mp == "mixte":
            rep["especes"] += v.get("montant_especes", 0)
            rep["tpe"]     += v.get("montant_tpe", 0)
        elif mp in rep:
            rep[mp] += v.get("total", 0)
        else:
            rep["especes"] += v.get("total", 0)
    return {k: round(val, 2) for k, val in rep.items()}

def _filtrer_mouvements(data, debut=None, fin=None):
    """Filtre les mouvements de caisse par période (date)."""
    mouvements = data.get("mouvements_caisse", [])
    if debut: mouvements = [m for m in mouvements if m.get("date","") >= debut]
    if fin:   mouvements = [m for m in mouvements if m.get("date","") <= fin]
    return mouvements

def _total_mouvements_especes(mouvements):
    """Somme des mouvements de caisse qui affectent les espèces.

    Un remboursement client (le client donne de l'argent) est une ENTRÉE
    d'espèces (+). Si un jour un remboursement d'avoir (le commerce rend
    de l'argent au client) est ajouté, il faudra le compter en sortie (-)."""
    total = 0.0
    for m in mouvements:
        if m.get("type") == "remboursement_client":
            total += m.get("montant", 0)
        elif m.get("type") == "remboursement_avoir":
            total -= m.get("montant", 0)
    return round(total, 2)

def trouver_par_code_barre(data, code):
    code = code.strip()
    if not code: return None
    for cat, liste in data["catalogue"].items():
        for p in liste:
            if p.get("code_barre","").strip() == code:
                return p
    return None

# =============================================================================
#  MIDDLEWARE : vérification session
# =============================================================================
def login_requis(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return decorated

def gerant_requis(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login_page"))
        if session["user"].get("role") not in ("gerant", "superadmin"):
            return jsonify({"error":"Accès refusé"}), 403
        return f(*args, **kwargs)
    return decorated

def livreur_requis(f):
    """Accès réservé au livreur lui-même (pour ses propres routes) ou au
    gérant/superadmin (pour consultation)."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login_page"))
        if session["user"].get("role") not in ("livreur", "gerant", "superadmin"):
            return jsonify({"error":"Accès refusé"}), 403
        return f(*args, **kwargs)
    return decorated

# =============================================================================
#  ROUTES — PAGES
# =============================================================================
@app.route("/")
def index():
    if "user" not in session:
        return redirect(url_for("login_page"))
    if session["user"].get("role") == "livreur":
        return redirect(url_for("livreur_page"))
    return redirect(url_for("caisse_page"))

@app.route("/menu")
def menu_public():
    """Page publique du menu — accessible sans connexion, destinée à être
    ouverte en scannant le QR code affiché en salle ou imprimé sur le
    ticket. Affiche les produits du catalogue, leur prix, et les
    allergènes éventuels (jamais la recette ni les coûts internes)."""
    data = charger_donnees()
    br   = charger_branding()
    ingredients = data.get("ingredients", [])
    menu = {}
    for cat, produits in data["catalogue"].items():
        lignes = []
        for p in produits:
            if not p.get("nom"):
                continue
            lignes.append({
                "nom": p["nom"],
                "prix": p.get("prix", 0),
                "allergenes": calculer_allergenes_produit(p, ingredients),
            })
        if lignes:
            menu[cat] = lignes
    return render_template("menu_public.html", br=br, menu=menu)

@app.route("/login")
def login_page():
    actif, jours, msg = verifier_licence()
    br   = charger_branding()
    data = charger_donnees()
    users = list(data["utilisateurs"].keys())
    # superadmin accessible via sélection manuelle dans le dropdown
    return render_template("login.html", br=br, users=users,
                           licence_ok=actif, licence_msg=msg, jours=jours)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login_page"))

@app.route("/changer_mot_de_passe")
@login_requis
def changer_mot_de_passe_page():
    """Page de changement de mot de passe obligatoire (affichée quand le
    compte a un mot de passe temporaire généré par le Super Admin)."""
    br = charger_branding()
    return render_template("changer_mot_de_passe.html", br=br)

@app.route("/api/changer_mot_de_passe", methods=["POST"])
@login_requis
def api_changer_mot_de_passe():
    login = session["user"]["login"]
    body = request.get_json()
    nouveau = body.get("nouveau_mdp","").strip()
    confirmation = body.get("confirmation_mdp","").strip()

    if not nouveau or len(nouveau) < 4:
        return jsonify({"ok":False,"msg":"Le mot de passe doit contenir au moins 4 caractères."})
    if nouveau != confirmation:
        return jsonify({"ok":False,"msg":"Les deux mots de passe ne correspondent pas."})

    data = charger_donnees()
    user = data["utilisateurs"].get(login)
    if not user:
        return jsonify({"ok":False,"msg":"Utilisateur introuvable."}), 404

    user["mdp"] = _hacher(nouveau)
    user["mdp_a_changer"] = False
    sauvegarder_donnees(data)
    return jsonify({"ok":True, "msg":"Mot de passe changé avec succès.",
                     "redirect": "/cuisine" if user["role"]=="cuisine" else "/caisse"})

@app.route("/caisse")
@login_requis
def caisse_page():
    if session["user"].get("role") == "livreur":
        return redirect(url_for("livreur_page"))
    actif, jours, msg = verifier_licence()
    if not actif and session["user"]["login"] != SUPER_ADMIN_LOGIN:
        session.clear()
        return redirect(url_for("login_page"))
    data = charger_donnees()
    user_actuel = data["utilisateurs"].get(session["user"]["login"], {})
    if user_actuel.get("mdp_a_changer"):
        return redirect(url_for("changer_mot_de_passe_page"))
    br   = charger_branding()
    cats = list(data["catalogue"].keys())
    return render_template("caisse.html", br=br, user=session["user"],
                           cats=cats, catalogue=data["catalogue"],
                           licence_msg=msg if 0 < jours <= 7 else "")

@app.route("/clients")
@login_requis
def clients_page():
    if session["user"].get("role") not in ("gerant","vendeur","superadmin"):
        return redirect(url_for("caisse_page"))
    br = charger_branding()
    return render_template("clients.html", br=br, user=session["user"])

@app.route("/gerant")
@gerant_requis
def gerant_page():
    data = charger_donnees()
    br   = charger_branding()
    today = datetime.date.today().strftime("%Y-%m-%d")
    return render_template("gerant.html", br=br, user=session["user"], today=today,
                           data=data, cats=list(data["catalogue"].keys()))

@app.route("/livreur")
@login_requis
def livreur_page():
    if session["user"].get("role") not in ("livreur","gerant","superadmin"):
        return redirect(url_for("caisse_page"))
    br = charger_branding()
    data = charger_donnees()
    today = datetime.date.today().strftime("%Y-%m-%d")
    return render_template("livreur.html", br=br, user=session["user"], today=today,
                           catalogue=data["catalogue"], cats=list(data["catalogue"].keys()))

@app.route("/superadmin")
@login_requis
def superadmin_page():
    if session["user"]["login"] != SUPER_ADMIN_LOGIN:
        return redirect(url_for("caisse_page"))
    br   = charger_branding()
    lic  = charger_licence()
    _, jours, msg = verifier_licence()
    data = charger_donnees()
    users    = data.get("utilisateurs", {})
    nb_users = len(users)
    return render_template("superadmin.html", br=br, licence=lic,
                           jours=jours, msg=msg, users=users, nb_users=nb_users)

# =============================================================================
#  ROUTES — API AUTHENTIFICATION
# =============================================================================
@app.route("/api/login", methods=["POST"])
def api_login():
    body  = request.get_json()
    login = body.get("login","").strip()
    mdp   = body.get("mdp","").strip()

    # Super admin
    if login == SUPER_ADMIN_LOGIN and _hacher(mdp) == SUPER_ADMIN_MDP:
        session["user"] = {"login":login,"nom":"Super Admin","role":"superadmin"}
        return jsonify({"ok":True,"role":"superadmin","redirect":"/superadmin"})

    # Vérifier licence
    actif, _, _ = verifier_licence()

    data = charger_donnees()
    user = data["utilisateurs"].get(login)
    if user and user["mdp"] == _hacher(mdp):
        if not actif:
            return jsonify({"ok":False,"msg":"Abonnement expiré. Contactez votre administrateur."})
        session["user"] = {"login":login,"nom":user["nom"],"role":user["role"]}
        if user.get("mdp_a_changer"):
            return jsonify({"ok":True,"role":user["role"],"redirect":"/changer_mot_de_passe"})
        # Redirection selon le rôle
        redirect_url = "/cuisine" if user["role"] == "cuisine" else "/caisse"
        return jsonify({"ok":True,"role":user["role"],"redirect":redirect_url})

    return jsonify({"ok":False,"msg":"Code PIN incorrect."})

# ---- Protection anti brute-force pour /api/login_pin ----
_LOGIN_ATTEMPTS = {}  # {ip: {"fails": int, "bloque_jusqu": timestamp}}
_LOGIN_MAX_ESSAIS = 5        # tentatives échouées avant blocage
_LOGIN_BLOCAGE_SEC = 60       # durée du blocage (secondes), double à chaque récidive

@app.route("/api/login_pin", methods=["POST"])
def api_login_pin():
    """Connexion directe par code PIN unique (sans choisir l'utilisateur)."""
    ip  = request.remote_addr or "?"
    now = time.time()
    etat = _LOGIN_ATTEMPTS.get(ip, {"fails": 0, "bloque_jusqu": 0, "duree": _LOGIN_BLOCAGE_SEC})

    # Vérifier si bloqué
    if now < etat["bloque_jusqu"]:
        attente = int(etat["bloque_jusqu"] - now)
        minutes = attente // 60
        secondes = attente % 60
        if minutes > 0:
            msg = f"⛔ Trop de tentatives. Réessayez dans {minutes} min {secondes}s."
        else:
            msg = f"⛔ Trop de tentatives. Réessayez dans {secondes}s."
        return jsonify({"ok":False,"msg":msg})

    pin = request.get_json().get("mdp","").strip()
    if not pin:
        return jsonify({"ok":False,"msg":"Entrez votre code."})

    pin_hash = _hacher(pin)

    def _echec():
        etat["fails"] += 1
        if etat["fails"] >= _LOGIN_MAX_ESSAIS:
            etat["bloque_jusqu"] = now + etat["duree"]
            etat["duree"] = min(etat["duree"] * 2, 3600)  # double, max 1h
            etat["fails"] = 0
        _LOGIN_ATTEMPTS[ip] = etat

    def _succes():
        _LOGIN_ATTEMPTS.pop(ip, None)

    # Super admin
    if pin_hash == SUPER_ADMIN_MDP:
        _succes()
        session["user"] = {"login":SUPER_ADMIN_LOGIN,"nom":"Super Admin","role":"superadmin"}
        return jsonify({"ok":True,"role":"superadmin","redirect":"/superadmin"})

    # Vérifier licence
    actif, _, _ = verifier_licence()

    data = charger_donnees()
    for login, user in data["utilisateurs"].items():
        if user["mdp"] == pin_hash:
            if not actif:
                return jsonify({"ok":False,"msg":"Abonnement expiré. Contactez votre administrateur."})
            _succes()
            session["user"] = {"login":login,"nom":user["nom"],"role":user["role"]}
            if user.get("mdp_a_changer"):
                return jsonify({"ok":True,"role":user["role"],"redirect":"/changer_mot_de_passe"})
            redirect_url = "/cuisine" if user["role"] == "cuisine" else "/caisse"
            return jsonify({"ok":True,"role":user["role"],"redirect":redirect_url})

    _echec()
    return jsonify({"ok":False,"msg":"Code incorrect."})

# =============================================================================
#  ROUTES — API CAISSE
# =============================================================================
@app.route("/api/produits/<cat>")
@login_requis
def api_produits(cat):
    data = charger_donnees()
    return jsonify(data["catalogue"].get(cat, []))

@app.route("/api/produits/recherche")
@login_requis
def api_produits_recherche():
    """Recherche un produit par nom ou code-barres dans TOUT le catalogue."""
    q = request.args.get("q","").strip().lower()
    if len(q) < 2:
        return jsonify([])
    data = charger_donnees()
    resultats = []
    for cat, prods in data["catalogue"].items():
        for p in prods:
            nom = p.get("nom","").lower()
            cb  = str(p.get("code_barre","")).lower()
            cbs = [str(c.get("code","")).lower() for c in p.get("codes_barres",[]) or []]
            if q in nom or q in cb or any(q in c for c in cbs):
                p2 = dict(p)
                p2["categorie"] = cat
                resultats.append(p2)
                if len(resultats) >= 50:
                    return jsonify(resultats)
    return jsonify(resultats)

@app.route("/api/scanner", methods=["POST"])
@login_requis
def api_scanner():
    code = request.get_json().get("code","").strip()
    data = charger_donnees()

    # 1. Code-barre PRINCIPAL
    for cat, prods in data["catalogue"].items():
        for prod in prods:
            if prod.get("code_barre","").strip() == code:
                return jsonify({"ok":True,"produit":prod,"categorie":cat})

    # 2. codes_barres variantes/packs (PRIORITÉ HAUTE — avant les tailles)
    for cat, prods in data["catalogue"].items():
        for prod in prods:
            for cb in prod.get("codes_barres", []) or []:
                if str(cb.get("code","")).strip() == code:
                    p2 = dict(prod)
                    p2["prix"]         = float(cb.get("prix", prod["prix"]))
                    p2["nom_variante"] = cb.get("nom_variante","")
                    p2["qte_par_pack"] = int(cb.get("qte_par_pack", 1) or 1)
                    p2["_nom_base"]    = prod["nom"]
                    p2["tailles"]      = []  # vider — pas de modal
                    if p2["nom_variante"]:
                        p2["nom"] = prod["nom"] + " (" + p2["nom_variante"] + ")"
                    return jsonify({"ok":True,"produit":p2,"variante":cb,"categorie":cat})

    # 3. Code-barre d'une taille spécifique
    for cat, prods in data["catalogue"].items():
        for prod in prods:
            tailles_code = [t for t in prod.get("tailles", [])
                           if str(t.get("code_barre","")).strip() == code]
            if tailles_code:
                if len(tailles_code) == 1:
                    t = tailles_code[0]
                    p2 = dict(prod)
                    p2["prix"]         = float(t.get("prix", prod["prix"]))
                    p2["nom_variante"] = t.get("nom","")
                    p2["qte_par_pack"] = 1
                    p2["_nom_base"]    = prod["nom"]
                    p2["tailles"]      = []
                    if p2["nom_variante"]:
                        p2["nom"] = prod["nom"] + " (" + p2["nom_variante"] + ")"
                    return jsonify({"ok":True,"produit":p2,"taille":t,"categorie":cat})
                else:
                    # Plusieurs tailles avec ce code → afficher seulement celles-ci
                    p2 = dict(prod)
                    p2["tailles"]   = tailles_code
                    p2["_nom_base"] = prod["nom"]
                    return jsonify({"ok":True,"produit":p2,"taille_multiple":True,"categorie":cat})

    return jsonify({"ok":False,"msg":f"Code introuvable : {code}"})

# =============================================================================
#  GESTION DES TABLES
# =============================================================================
@app.route("/api/tables")
@login_requis
def api_tables():
    data   = charger_donnees()
    tables = data.get("tables", {})
    return jsonify(tables)

@app.route("/api/table/ouvrir", methods=["POST"])
@login_requis
def api_table_ouvrir():
    body      = request.get_json()
    table_num = str(body.get("table_num","")).strip()
    data      = charger_donnees()
    tables    = data.get("tables", {})
    if table_num not in tables:
        tables[table_num] = {"statut":"occupee","articles":[],"heure_ouverture":"","vendeur":""}
    t = tables[table_num]
    t["statut"]          = "occupee"
    t["heure_ouverture"] = datetime.datetime.now().strftime("%H:%M")
    t["vendeur"]         = session["user"]["nom"]
    data["tables"] = tables
    sauvegarder_donnees(data)
    return jsonify({"ok":True,"table":t})

@app.route("/api/table/ajouter_article", methods=["POST"])
@login_requis
def api_table_ajouter_article():
    """Ajoute des articles à une table, enregistre la vente immédiatement dans le journal."""
    body      = request.get_json()
    table_num = str(body.get("table_num","")).strip()
    articles  = body.get("articles",[])
    mode_paiement = body.get("mode_paiement","especes")

    data   = charger_donnees()
    tables = data.get("tables", {})

    if table_num not in tables:
        tables[table_num] = {"statut":"occupee","articles":[],
                             "heure_ouverture":datetime.datetime.now().strftime("%H:%M"),
                             "vendeur":session["user"]["nom"]}
    tables[table_num]["statut"] = "occupee"

    # Fusionner articles dans la table
    for new_art in articles:
        found = False
        for ex_art in tables[table_num]["articles"]:
            if ex_art["nom"] == new_art["nom"]:
                ex_art["qte"] += new_art["qte"]; found = True; break
        if not found:
            tables[table_num]["articles"].append(new_art)
    data["tables"] = tables

    # ---- Enregistrer immédiatement dans le journal ----
    total_cmd = sum(a.get("prix",0) * a.get("qte",1) for a in articles)
    vente = {
        "id":            str(uuid.uuid4())[:8],
        "date":          datetime.date.today().strftime("%Y-%m-%d"),
        "heure":         datetime.datetime.now().strftime("%H:%M:%S"),
        "login":         session["user"]["login"],
        "vendeur":       session["user"]["nom"],
        "total":         round(total_cmd, 2),
        "mode_paiement": "table",
        "table_num":     table_num,
        "montant_especes": 0,
        "montant_tpe":     0,
        "articles":      [{"nom":a["nom"],"qte":a["qte"],"prix":a.get("prix",0),
                           "sous_total":round(a.get("prix",0)*a.get("qte",1),2),
                           "note":a.get("note","")} for a in articles],
    }
    data.setdefault("journal",[]).append(vente)

    # ---- Décrémenter stocks + ingrédients dès l'envoi en cuisine ----
    for item in articles:
        nom_base     = item.get("_nom_base") or item["nom"].split(" (")[0]
        qte_par_pack = int(item.get("qte_par_pack", 1) or 1)
        qte_totale   = item["qte"] * qte_par_pack
        _, _, p = trouver_produit(data, nom_base)
        if p:
            p["stock"] = p.get("stock", 0) - qte_totale
            for ig in p.get("recette", []):
                qtu = float(ig.get("quantite",0)) * qte_totale
                for ing in data.get("ingredients", []):
                    if ing["id"] == ig.get("ingredient_id",""):
                        ing["stock"] = round(ing.get("stock",0) - qtu, 3); break

    sauvegarder_donnees(data)

    # Préparer le bon de cuisine
    cfg      = data["config_ticket"]
    w        = cfg.get("largeur_ticket", 42)
    vente_tmp = {
        "id":       f"T{table_num}",
        "date":     datetime.date.today().strftime("%Y-%m-%d"),
        "heure":    datetime.datetime.now().strftime("%H:%M:%S"),
        "vendeur":  session["user"]["nom"],
        "total":    0,
        "table_num": table_num,
        "articles": [{"nom":a["nom"],"qte":a["qte"],"prix":a.get("prix",0),
                      "sous_total":0,"note":a.get("note","")} for a in articles]
    }

    bon_cuisine_text = ""
    for imp in data.get("imprimantes",[]):
        if imp.get("type") == "cuisine" and imp.get("actif") and imp.get("imprimante_win"):
            cats_filtre = imp.get("categories", [])
            arts_c = []
            for art in vente_tmp["articles"]:
                cat_art, _, _ = trouver_produit(data, art["nom"].split(" (")[0])
                if not cats_filtre or cat_art in cats_filtre:
                    arts_c.append(art)
            if arts_c:
                lignes_c = _generer_bon_cuisine_lignes(vente_tmp, imp["nom"], arts_c, cfg, w)
                _imprimer_windows(imp["imprimante_win"], lignes_c, titre=f"Table {table_num}", cutter=imp.get('cutter',True), beep=imp.get('beep',False))
                if not bon_cuisine_text:
                    bon_cuisine_text = "\n".join(lignes_c)

    # Si pas d'imprimante cuisine configurée → générer le texte quand même
    if not bon_cuisine_text:
        lignes_c = _generer_bon_cuisine_lignes(vente_tmp, "CUISINE", articles, cfg, w)
        bon_cuisine_text = "\n".join(lignes_c)

    # Envoyer à la messagerie cuisine
    with _messages_lock:
        msg_cuisine = {
            "id":            str(uuid.uuid4())[:8],
            "heure":         datetime.datetime.now().strftime("%H:%M:%S"),
            "vendeur":       session["user"]["nom"],
            "login_vendeur": session["user"]["login"],
            "table":         f"Table {table_num}",
            "note":          "",
            "articles":      [{"nom":a["nom"],"qte":a["qte"],"note":a.get("note","")} for a in articles],
            "statut":        "nouveau",
        }
        _messages_cuisine.append(msg_cuisine)

    return jsonify({"ok":True,"table":tables[table_num],
                    "bon_cuisine":bon_cuisine_text,
                    "nb_imp_cuisine": len([i for i in data.get("imprimantes",[])
                                          if i.get("type")=="cuisine" and i.get("actif") and i.get("imprimante_win")])})

@app.route("/api/table/addition", methods=["POST"])
@login_requis
def api_table_addition():
    """Imprime l'addition d'une table et la libère. Vente déjà enregistrée lors de l'envoi cuisine."""
    body           = request.get_json()
    table_num      = str(body.get("table_num","")).strip()
    mode_paiement  = body.get("mode_paiement","especes")
    montant_especes= float(body.get("montant_especes", 0))
    montant_tpe    = float(body.get("montant_tpe", 0))
    data           = charger_donnees()
    tables         = data.get("tables", {})
    t              = tables.get(table_num)
    if not t or not t.get("articles"):
        return jsonify({"ok":False,"msg":"Table vide ou introuvable"})

    cfg   = data["config_ticket"]
    w     = cfg.get("largeur_ticket", 42)
    total = sum(a["prix"]*a["qte"] for a in t["articles"])

    # Construire un récapitulatif pour le ticket d'addition
    vente_recap = {
        "id":             "ADDITION",
        "date":           datetime.date.today().strftime("%Y-%m-%d"),
        "heure":          datetime.datetime.now().strftime("%H:%M:%S"),
        "login":          session["user"]["login"],
        "vendeur":        session["user"]["nom"],
        "total":          round(total, 2),
        "mode_paiement":  mode_paiement,
        "table_num":      table_num,
        "montant_especes":round(montant_especes, 2),
        "montant_tpe":    round(montant_tpe, 2),
        "articles":       [{"nom":a["nom"],"qte":a["qte"],"prix":a["prix"],
                            "sous_total":round(a["prix"]*a["qte"],2),"note":a.get("note","")} for a in t["articles"]],
    }

    # Vider la table (vente déjà dans le journal)
    tables[table_num] = {"statut":"libre","articles":[],"heure_ouverture":"","vendeur":""}
    data["tables"] = tables
    sauvegarder_donnees(data)

    # Imprimer l'addition
    lignes = _generer_ticket_lignes(vente_recap, cfg, w)
    resultats_impression = []
    qr_url = (f"http://{_IP_LOCALE}:5000/menu") if cfg.get("afficher_qr_menu") else None
    for imp in data.get("imprimantes",[]):
        if imp.get("type")=="client" and imp.get("actif") and imp.get("imprimante_win"):
            ok_imp, msg_imp = _imprimer_windows(imp["imprimante_win"], lignes, titre=f"Addition Table {table_num}", cutter=imp.get('cutter',True), beep=imp.get('beep',False), qr_url=qr_url)
            resultats_impression.append({"imprimante":imp["nom"],"type":"client","ok":ok_imp,"msg":msg_imp})

    nb_imp = len([i for i in data.get("imprimantes",[]) if i.get("type")=="client" and i.get("actif") and i.get("imprimante_win")])
    return jsonify({"ok":True,"ticket":"\n".join(lignes),"total":total,"vente":vente_recap,
                    "impression":resultats_impression,"nb_imprimantes":nb_imp})

@app.route("/api/tpe/transaction", methods=["POST"])
@login_requis
def api_tpe_transaction():
    """Lance une transaction TPE et attend la validation."""
    body    = request.get_json()
    montant = float(body.get("montant", 0))
    data    = charger_donnees()
    tpe_cfg = data.get("tpe", {})

    if not tpe_cfg.get("actif"):
        return jsonify({"ok":False,"msg":"TPE non configuré"})

    ip   = tpe_cfg.get("ip","")
    port = int(tpe_cfg.get("port", 9101))

    # Simuler la transaction TPE (protocole simplifié)
    # En production : envoyer la commande au TPE via socket
    if not ip:
        return jsonify({"ok":True,"simule":True,
                        "msg":f"Transaction simulée : {montant:.2f} MAD"})
    try:
        import socket
        s = socket.create_connection((ip, port), timeout=10)
        # Commande basique ESC/POS ou NEXO selon le terminal
        cmd = f"PAIEMENT;{montant:.2f};EUR\r\n".encode()
        s.sendall(cmd)
        # Attendre la réponse (timeout 30s)
        s.settimeout(30)
        try:
            rep = s.recv(256).decode("utf-8", errors="ignore").strip()
        except Exception:
            rep = "TIMEOUT"
        s.close()
        ok = "OK" in rep.upper() or "ACCEPT" in rep.upper()
        return jsonify({"ok":ok,"reponse":rep,
                        "msg":"✅ Paiement accepté" if ok else f"❌ Refusé : {rep}"})
    except Exception as e:
        return jsonify({"ok":False,"msg":str(e)})

@app.route("/api/tpe/annuler", methods=["POST"])
@login_requis
def api_tpe_annuler():
    """Annule une transaction TPE en cours."""
    return jsonify({"ok":True,"msg":"Transaction annulée"})

@app.route("/api/user/device_type")
@login_requis
def api_user_device_type():
    """Détecte si l'utilisateur est sur PC ou téléphone."""
    ua = request.headers.get("User-Agent","").lower()
    is_mobile = any(x in ua for x in ["mobile","android","iphone","ipad","tablet"])
    return jsonify({"mobile": is_mobile, "pc": not is_mobile})

@app.route("/api/table/vider", methods=["POST"])
@login_requis
def api_table_vider():
    """Vide une table sans enregistrer de vente."""
    table_num = str(request.get_json().get("table_num","")).strip()
    data = charger_donnees()
    tables = data.get("tables",{})
    tables[table_num] = {"statut":"libre","articles":[],"heure_ouverture":"","vendeur":""}
    data["tables"] = tables
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/table/config_complet", methods=["POST"])
@gerant_requis
def api_table_config_complet():
    """Remplace complètement la liste des tables."""
    body   = request.get_json()
    tables = body.get("tables", {})
    data   = charger_donnees()
    data["tables"] = tables
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/table/config", methods=["POST"])
@gerant_requis
def api_table_config():
    """Configure le nombre et noms des tables."""
    body    = request.get_json()
    tables_config = body.get("tables",[])  # ["1","2","3","T1","Terrasse 1"…]
    data    = charger_donnees()
    tables  = data.get("tables",{})
    for t in tables_config:
        t = str(t).strip()
        if t and t not in tables:
            tables[t] = {"statut":"libre","articles":[],"heure_ouverture":"","vendeur":""}
    data["tables"] = tables
    sauvegarder_donnees(data)
    return jsonify({"ok":True})



@app.route("/api/vente/annuler", methods=["POST"])
@gerant_requis
def api_vente_annuler():
    """Annule une vente : la retire du journal et réajuste le stock."""
    body = request.get_json()
    vid  = str(body.get("id","")).strip()
    if not vid:
        return jsonify({"ok":False,"msg":"ID manquant"})

    data    = charger_donnees()
    journal = data.get("journal",[])

    # Trouver la vente
    vente = next((v for v in journal if str(v.get("id","")) == vid), None)
    if not vente:
        return jsonify({"ok":False,"msg":f"Vente #{vid} introuvable"})

    # Réajuster le stock (remettre les quantités)
    for item in vente.get("articles",[]):
        nom_base     = item.get("_nom_base") or item["nom"].split(" (")[0]
        qte_par_pack = int(item.get("qte_par_pack",1) or 1)
        qte_totale   = item["qte"] * qte_par_pack
        _, _, p = trouver_produit(data, nom_base)
        if p:
            p["stock"] = p.get("stock",0) + qte_totale
            # Remettre les ingrédients MP
            for ig in p.get("recette",[]):
                qtu = float(ig.get("quantite",0)) * qte_totale
                for ing in data.get("ingredients",[]):
                    if ing["id"] == ig.get("ingredient_id",""):
                        ing["stock"] = round(ing.get("stock",0) + qtu, 3)
                        break

    # Si vente à crédit, retirer le montant du solde dû du client
    if vente.get("mode_paiement") == "credit" and vente.get("client_id"):
        for c in data.get("clients", []):
            if c["id"] == vente["client_id"]:
                c["solde_du"] = round(c.get("solde_du", 0) - vente.get("total", 0), 2)
                c.setdefault("historique", []).append({
                    "date":   datetime.date.today().strftime("%Y-%m-%d"),
                    "heure":  datetime.datetime.now().strftime("%H:%M:%S"),
                    "type":   "annulation",
                    "montant": round(vente.get("total", 0), 2),
                    "vendeur": session["user"]["nom"],
                    "note":   f"Annulation vente #{vid}",
                })
                break

    # Retirer la vente du journal
    data["journal"] = [v for v in journal if str(v.get("id","")) != vid]
    sauvegarder_donnees(data)
    return jsonify({"ok":True,"msg":f"Vente #{vid} annulée"})

@app.route("/api/vente", methods=["POST"])
@login_requis
def api_vente():
    """Enregistre une vente, imprime sur les imprimantes configurées et retourne le ticket."""
    body           = request.get_json()
    panier         = body.get("panier", [])
    mode_paiement  = body.get("mode_paiement", "especes")  # especes | tpe | mixte | cheque | credit | livreur
    table_num      = body.get("table_num", "")
    montant_especes= float(body.get("montant_especes", 0))
    montant_tpe    = float(body.get("montant_tpe", 0))
    client_id      = body.get("client_id", "")
    livreur_login  = body.get("livreur_login", "")

    if not panier:
        return jsonify({"ok":False,"msg":"Panier vide"})

    # Vente à crédit : un client doit être sélectionné
    client = None
    if mode_paiement == "credit":
        if not client_id:
            return jsonify({"ok":False,"msg":"Sélectionnez un client pour une vente à crédit"})
        data_check = charger_donnees()
        client = next((c for c in data_check.get("clients",[]) if c["id"] == client_id), None)
        if not client:
            return jsonify({"ok":False,"msg":"Client introuvable"})

    # Chargement camionnette : un livreur doit être sélectionné
    livreur = None
    if mode_paiement == "livreur":
        if not livreur_login:
            return jsonify({"ok":False,"msg":"Sélectionnez un livreur pour charger sa camionnette"})
        data_check = charger_donnees()
        if data_check.get("utilisateurs",{}).get(livreur_login,{}).get("role") != "livreur":
            return jsonify({"ok":False,"msg":"Livreur introuvable"})
        livreur = data_check["utilisateurs"][livreur_login]

    data  = charger_donnees()
    total = sum(item["prix"] * item["qte"] for item in panier)

    # Décrémenter stocks produits + ingrédients
    for item in panier:
        # Nom de base = nom sans la variante entre parenthèses
        nom_base = item.get("_nom_base") or item["nom"].split(" (")[0]
        # qte_par_pack : si c'est un pack de 6, on déduit 6 unités du stock
        qte_par_pack = int(item.get("qte_par_pack", 1) or 1)
        qte_totale   = item["qte"] * qte_par_pack

        _, idx, p = trouver_produit(data, nom_base)
        if p:
            p["stock"] = p.get("stock", 0) - qte_totale
            for ingredient_use in p.get("recette", []):
                ing_id      = ingredient_use.get("ingredient_id","")
                qte_utilise = float(ingredient_use.get("quantite",0)) * qte_totale
                for ing in data.get("ingredients",[]):
                    if ing["id"] == ing_id:
                        ing["stock"] = round(ing.get("stock",0) - qte_utilise, 3)
                        break

    # Enregistrer vente
    vente = {
        "id":             str(uuid.uuid4())[:8],
        "date":           datetime.date.today().strftime("%Y-%m-%d"),
        "heure":          datetime.datetime.now().strftime("%H:%M:%S"),
        "login":          session["user"]["login"],
        "vendeur":        session["user"]["nom"],
        "total":          round(total, 2),
        "mode_paiement":  mode_paiement,
        "table_num":      table_num,
        "montant_especes":round(montant_especes, 2) if mode_paiement in ("especes","mixte") else 0,
        "montant_tpe":    round(montant_tpe, 2)    if mode_paiement in ("tpe","mixte")    else 0,
        "client_id":      client_id if mode_paiement == "credit" else "",
        "client_nom":     client["nom"] if client else "",
        "livreur_login":  livreur_login if mode_paiement == "livreur" else "",
        "livreur_nom":    livreur["nom"] if livreur else "",
        "articles":       [{"nom":i["nom"],"qte":i["qte"],"prix":i["prix"],
                            "sous_total":round(i["prix"]*i["qte"],2),
                            "note":i.get("note","")} for i in panier],
    }
    data["journal"].append(vente)

    # Vente à crédit : augmenter le solde dû du client
    if mode_paiement == "credit" and client:
        for c in data["clients"]:
            if c["id"] == client_id:
                c["solde_du"] = round(c.get("solde_du", 0) + total, 2)
                c.setdefault("historique", []).append({
                    "date":   vente["date"],
                    "heure":  vente["heure"],
                    "type":   "credit",
                    "montant": round(total, 2),
                    "vendeur": session["user"]["nom"],
                    "note":   f"Vente #{vente['id']}",
                })
                break

    # Chargement camionnette : ajouter les articles au stock du livreur et
    # augmenter le solde qu'il doit remettre au gérant. Vendu au prix
    # catalogue normal, déjà comptabilisé dans le CA ci-dessus — le livreur
    # n'a pas de marge, il doit la totalité au gérant.
    if mode_paiement == "livreur" and livreur_login:
        stock_livreur = data.setdefault("livreurs_stock", {}).setdefault(livreur_login, [])
        for item in panier:
            nom_base = item.get("_nom_base") or item["nom"].split(" (")[0]
            qte = item["qte"]
            prix = item["prix"]
            existant = next((s for s in stock_livreur if s["nom"] == item["nom"]), None)
            if existant:
                existant["qte"] = round(existant["qte"] + qte, 3)
            else:
                stock_livreur.append({"nom": item["nom"], "qte": round(qte,3), "prix": prix})

        soldes = data.setdefault("livreurs_soldes", {})
        soldes[livreur_login] = round(soldes.get(livreur_login, 0) + total, 2)

    # Vider la table si elle était occupée
    if table_num:
        tables = data.get("tables", {})
        if table_num in tables:
            tables[table_num] = {"statut":"libre","articles":[],"heure_ouverture":"","vendeur":""}
            data["tables"] = tables

    sauvegarder_donnees(data)

    cfg = data["config_ticket"]
    w   = cfg.get("largeur_ticket", 42)

    # ---- Impression ----
    imprimantes         = [i for i in data.get("imprimantes",[]) if i.get("actif", True)]
    resultats_impression = []

    for imp in imprimantes:
        nom_win = imp.get("imprimante_win","").strip()
        if not nom_win:
            continue
        if imp["type"] == "client":
            lignes = _generer_ticket_lignes(vente, cfg, w)
            qr_url = (f"http://{_IP_LOCALE}:5000/menu") if cfg.get("afficher_qr_menu") else None
            ok, msg_p = _imprimer_windows(nom_win, lignes, titre=f"Ticket {vente['id']}", qr_url=qr_url)
            resultats_impression.append({"imprimante":imp["nom"],"type":"client","ok":ok,"msg":msg_p})
        elif imp["type"] == "cuisine":
            cats_filtre = imp.get("categories", [])
            articles_cuisine = []
            for art in vente["articles"]:
                nom_base = art["nom"].split(" (")[0]
                cat_art, _, _ = trouver_produit(data, nom_base)
                if not cats_filtre or cat_art in cats_filtre:
                    articles_cuisine.append(art)
            if articles_cuisine:
                lignes_c = _generer_bon_cuisine_lignes(vente, imp["nom"], articles_cuisine, cfg, w)
                ok, msg_p = _imprimer_windows(nom_win, lignes_c, titre=f"Cuisine {vente['id']}")
                resultats_impression.append({"imprimante":imp["nom"],"type":"cuisine","ok":ok,"msg":msg_p})

    ticket_texte = "\n".join(_generer_ticket_lignes(vente, cfg, w))
    return jsonify({"ok":True,"vente":vente,"ticket":ticket_texte,"total":total,
                    "impression":resultats_impression,
                    "nb_imprimantes":len([i for i in imprimantes if i.get("imprimante_win")])})


def _generer_ticket_lignes(vente, cfg, w=42):
    """Génère les lignes du ticket CLIENT avec toutes les options de personnalisation."""
    sep  = "=" * w
    sep2 = "-" * w

    lignes = [sep]

    # Message haut
    if cfg.get("message_haut","").strip():
        lignes.append(cfg["message_haut"].center(w))
        lignes.append(sep2)

    # En-tête commerce
    if cfg.get("afficher_logo", True):
        nom = cfg.get("nom_commerce","FastFood POS")
        lignes.append(f"  {nom}".center(w))
        if cfg.get("slogan",""):     lignes.append(cfg["slogan"].center(w))
        if cfg.get("adresse",""):   lignes.append(cfg["adresse"].center(w))
        if cfg.get("ville",""):     lignes.append(cfg["ville"].center(w))
        if cfg.get("telephone",""): lignes.append(f"Tel : {cfg['telephone']}".center(w))
        if cfg.get("email",""):     lignes.append(cfg["email"].center(w))
        if cfg.get("site_web",""):  lignes.append(cfg["site_web"].center(w))
        if cfg.get("ice",""):       lignes.append(f"ICE : {cfg['ice']}".center(w))
        if cfg.get("rc",""):        lignes.append(f"RC : {cfg['rc']}".center(w))

    if cfg.get("afficher_separateur", True): lignes.append(sep)
    else: lignes.append(sep2)

    if cfg.get("afficher_date", True):
        lignes.append(f"{vente['date']}  {vente['heure']}".center(w))
    if cfg.get("afficher_serveur", True):
        lignes.append(f"Vendeur : {vente['vendeur']}".center(w))
    # Table
    if vente.get("table_num",""):
        lignes.append(f"★  TABLE N°{vente['table_num']}  ★".center(w))

    lignes.append(sep2)
    # En-tête colonnes
    col_nom = w - 17
    lignes.append(f"{'QTE':<4} {'':<{col_nom}} {'TOTAL':>8}")
    lignes.append(sep2)

    total_ht = 0
    for art in vente["articles"]:
        sous_total = art["sous_total"]
        total_ht  += sous_total
        nom_art    = art["nom"]
        lignes.append(f"{art['qte']:<4} {nom_art[:col_nom]:<{col_nom}} {sous_total:>8.2f}")
        if art["qte"] > 1:
            lignes.append(f"     @ {art['prix']:.2f} MAD/u".ljust(w))
        if cfg.get("afficher_notes_cuisine", True) and art.get("note","").strip():
            lignes.append(f"     > {art['note'][:w-8]}")

    lignes.append(sep2)

    # TVA
    if cfg.get("afficher_tva") and cfg.get("taux_tva",0) > 0:
        taux = cfg["taux_tva"]
        ht   = round(total_ht / (1 + taux/100), 2)
        tva  = round(total_ht - ht, 2)
        lignes.append(f"{'HT':<{w-12}} {ht:>8.2f} MAD")
        lignes.append(f"{'TVA '+str(taux)+'%':<{w-12}} {tva:>8.2f} MAD")
        lignes.append(sep2)

    lignes.append(f"{'TOTAL':<{w-12}} {vente['total']:>8.2f} MAD")

    # Mode de paiement
    modes = {"especes":"💵 Espèces","tpe":"💳 TPE/Carte","mixte":"💵+💳 Mixte","cheque":"📄 Chèque","credit":"🤝 Crédit"}
    mp = vente.get("mode_paiement","especes")
    lignes.append(f"{'PAIEMENT':<{w-12}} {modes.get(mp, mp):>{12}}")
    if mp == "mixte":
        lignes.append(f"  Espèces : {vente.get('montant_especes',0):.2f} MAD")
        lignes.append(f"  TPE     : {vente.get('montant_tpe',0):.2f} MAD")
    if mp == "credit" and vente.get("client_nom"):
        lignes.append(f"  Client  : {vente['client_nom']}".ljust(w))
        lignes.append("  *** A REGLER ULTERIEUREMENT ***".center(w))
    lignes.append(sep)

    if cfg.get("message_bas","").strip():
        lignes.append(cfg["message_bas"].center(w))
        lignes.append(sep)

    lignes.append("")
    return lignes


def _generer_bon_cuisine_lignes(vente, nom_cuisine, articles, cfg, w=42):
    """Génère les lignes du BON de CUISINE avec les notes par article."""
    sep  = "=" * w
    sep2 = "-" * w
    titre = cfg.get("cuisine_titre", "BON DE CUISINE").strip() or "BON DE CUISINE"

    lignes = [sep]
    if cfg.get("cuisine_afficher_commerce", False) and cfg.get("nom_commerce","").strip():
        lignes.append(cfg["nom_commerce"].center(w))
    lignes.append(f"  🍳  {titre}".center(w))
    lignes.append(nom_cuisine.upper().center(w))
    if cfg.get("cuisine_afficher_table", True) and vente.get("table_num",""):
        lignes.append(f"★  TABLE N°{vente['table_num']}  ★".center(w))
    if cfg.get("cuisine_afficher_id", False) and vente.get("id",""):
        lignes.append(f"Commande #{vente['id']}".center(w))
    lignes.append(sep)
    if cfg.get("afficher_date", True):
        lignes.append(f"{vente['date']}  {vente['heure']}".center(w))
    if cfg.get("afficher_serveur", True):
        lignes.append(f"Vendeur : {vente['vendeur']}".center(w))
    lignes.append(sep2)

    for art in articles:
        # Article principal
        lignes.append(f"  x{art['qte']}   {art['nom']}")
        # Note cuisine si présente
        if art.get("note","").strip():
            lignes.append(f"        >> {art['note']}")
        lignes.append("")

    lignes.append(sep)
    lignes.append("")
    return lignes


def _generer_facture_lignes(vente, cfg, w=72):
    """Génère une facture A4/A5 mise en page avec toutes les infos."""
    sep  = "=" * w
    sep2 = "-" * w
    lignes = [sep]
    lignes.append(cfg.get("facture_titre","FACTURE / REÇU").center(w))
    lignes.append(sep)

    # Infos commerce
    nom = cfg.get("nom_commerce","FastFood POS")
    lignes.append(f"  {nom}")
    if cfg.get("slogan",""):     lignes.append(f"  {cfg['slogan']}")
    if cfg.get("adresse",""):   lignes.append(f"  {cfg['adresse']}")
    if cfg.get("ville",""):     lignes.append(f"  {cfg['ville']}")
    if cfg.get("telephone",""): lignes.append(f"  Tél : {cfg['telephone']}")
    if cfg.get("email",""):     lignes.append(f"  Email : {cfg['email']}")
    if cfg.get("site_web",""):  lignes.append(f"  Web : {cfg['site_web']}")
    if cfg.get("ice",""):       lignes.append(f"  ICE : {cfg['ice']}")
    if cfg.get("rc",""):        lignes.append(f"  RC : {cfg['rc']}")

    lignes.append(sep2)
    lignes.append(f"  Date    : {vente['date']}  {vente['heure']}")
    lignes.append(f"  Vendeur : {vente['vendeur']}")
    lignes.append(sep)

    col_nom = w - 32
    lignes.append(f"  {'DÉSIGNATION':<{col_nom}} {'QTÉ':>5} {'P.U.':>8} {'TOTAL':>10}")
    lignes.append(sep2)

    total_ht = 0
    for art in vente["articles"]:
        st = art["sous_total"]; total_ht += st
        lignes.append(f"  {art['nom'][:col_nom]:<{col_nom}} {art['qte']:>5} {art['prix']:>8.2f} {st:>10.2f}")
        if art.get("note","").strip():
            lignes.append(f"     Remarque : {art['note']}")

    lignes.append(sep2)
    if cfg.get("afficher_tva") and cfg.get("taux_tva",0) > 0:
        taux = cfg["taux_tva"]
        ht   = round(total_ht / (1 + taux/100), 2)
        tva  = round(total_ht - ht, 2)
        lignes.append(f"  {'Montant HT':<{w-20}} {ht:>10.2f} MAD")
        lignes.append(f"  {'TVA ' + str(taux) + '%':<{w-20}} {tva:>10.2f} MAD")
        lignes.append(sep2)
    lignes.append(f"  {'TOTAL TTC':<{w-20}} {vente['total']:>10.2f} MAD")
    lignes.append(sep)

    if cfg.get("facture_conditions",""):
        lignes.append(f"  Conditions : {cfg['facture_conditions']}")
    if cfg.get("facture_rib",""):
        lignes.append(f"  RIB : {cfg['facture_rib']}")
    if cfg.get("message_bas",""):
        lignes.append(sep2)
        lignes.append(cfg["message_bas"].center(w))
    lignes.append(sep)
    lignes.append("")
    return lignes

# =============================================================================
#  ROUTES — API GÉRANT
# =============================================================================
@app.route("/api/mes_stats")
@login_requis
def api_mes_stats():
    """Stats personnelles du vendeur connecté — accessible à tous (sans bénéfice/coût)."""
    data    = charger_donnees()
    journal = data["journal"]
    login_actuel = session["user"]["login"]
    debut = request.args.get("debut")
    fin   = request.args.get("fin")

    ventes = [v for v in journal if v.get("login") == login_actuel]
    if debut: ventes = [v for v in ventes if v["date"] >= debut]
    if fin:   ventes = [v for v in ventes if v["date"] <= fin]

    total = sum(v["total"] for v in ventes)
    moy   = total / len(ventes) if ventes else 0
    repartition = _repartition_modes(ventes)

    return jsonify({"ventes":list(reversed(ventes)),
                    "total":round(total,2),"nb":len(ventes),
                    "moyenne":round(moy,2),"repartition":repartition})

@app.route("/api/stats")
@gerant_requis
def api_stats():
    data    = charger_donnees()
    journal = data["journal"]
    filtre_login = request.args.get("login")
    debut        = request.args.get("debut")
    fin          = request.args.get("fin")

    ventes = journal
    if filtre_login and filtre_login != "Tous":
        ventes = [v for v in ventes if v["login"] == filtre_login]
    if debut: ventes = [v for v in ventes if v["date"] >= debut]
    if fin:   ventes = [v for v in ventes if v["date"] <= fin]

    total  = sum(v["total"] for v in ventes)
    moy    = total / len(ventes) if ventes else 0

    benefice = 0
    for v in ventes:
        for art in v.get("articles",[]):
            nom_base = art["nom"].split(" (")[0]
            _, _, p  = trouver_produit(data, nom_base)
            pa = p.get("prix_achat",0) if p else 0
            benefice += (art["prix"] - pa) * art["qte"]

    repartition = _repartition_modes(ventes)

    # Mouvements de caisse (remboursements clients, etc.) sur la même période
    mouvements = _filtrer_mouvements(data, debut, fin)
    total_mouvements_especes = _total_mouvements_especes(mouvements)
    especes_reelles = round(repartition["especes"] + total_mouvements_especes, 2)

    return jsonify({"ventes":list(reversed(ventes)),
                    "total":round(total,2),"nb":len(ventes),
                    "moyenne":round(moy,2),"benefice":round(benefice,2),
                    "repartition":repartition,
                    "mouvements_caisse":list(reversed(mouvements)),
                    "total_mouvements_especes":total_mouvements_especes,
                    "especes_reelles":especes_reelles})

@app.route("/api/stats/details_produits")
@gerant_requis
def api_stats_details_produits():
    """Détail des produits vendus : quantité totale + liste des ventes (date/heure/qté)."""
    data    = charger_donnees()
    journal = data["journal"]
    filtre_login = request.args.get("login")
    debut        = request.args.get("debut")
    fin          = request.args.get("fin")

    ventes = journal
    if filtre_login and filtre_login != "Tous":
        ventes = [v for v in ventes if v["login"] == filtre_login]
    if debut: ventes = [v for v in ventes if v["date"] >= debut]
    if fin:   ventes = [v for v in ventes if v["date"] <= fin]

    produits = {}
    for v in ventes:
        for art in v.get("articles", []):
            nom = art["nom"]
            if nom not in produits:
                produits[nom] = {"nom": nom, "qte_totale": 0, "ca_total": 0.0, "ventes": []}
            produits[nom]["qte_totale"] += art["qte"]
            produits[nom]["ca_total"]   += art["qte"] * art["prix"]
            produits[nom]["ventes"].append({
                "date":   v["date"],
                "heure":  v["heure"],
                "qte":    art["qte"],
                "prix":   art["prix"],
                "vendeur": v["vendeur"],
            })

    # Trier par quantité vendue décroissante, ventes par date/heure décroissantes
    resultats = sorted(produits.values(), key=lambda p: -p["qte_totale"])
    for p in resultats:
        p["ventes"].sort(key=lambda x: (x["date"], x["heure"]), reverse=True)
        p["ca_total"] = round(p["ca_total"], 2)

    return jsonify({"produits": resultats})


# ---- Export Excel ----
@app.route("/api/stats/excel")
@gerant_requis
def api_stats_excel():
    """Exporte le journal des ventes en fichier Excel (.xlsx)."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        return jsonify({"ok":False,"msg":"openpyxl non installé — pip install openpyxl"}), 400

    data   = charger_donnees()
    debut  = request.args.get("debut","")
    fin    = request.args.get("fin","")
    login  = request.args.get("login","")
    cfg    = charger_branding()

    ventes = data["journal"]
    if login and login != "Tous":
        ventes = [v for v in ventes if v.get("login") == login]
    if debut: ventes = [v for v in ventes if v.get("date","") >= debut]
    if fin:   ventes = [v for v in ventes if v.get("date","") <= fin]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Journal des ventes"

    # ---- Styles ----
    bleu   = PatternFill("solid", fgColor="1A237E")
    orange = PatternFill("solid", fgColor="FF8C00")
    gris   = PatternFill("solid", fgColor="ECEFF1")
    blanc  = Font(color="FFFFFF", bold=True, size=11)
    bold11 = Font(bold=True, size=11)
    bold13 = Font(bold=True, size=13)
    center = Alignment(horizontal="center", vertical="center")
    thin   = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin")
    )

    # ---- Titre ----
    ws.merge_cells("A1:G1")
    ws["A1"] = f"📊 Journal des ventes — {cfg.get('nom_app','FastFood POS')}"
    ws["A1"].font      = Font(bold=True, size=14, color="FFFFFF")
    ws["A1"].fill      = bleu
    ws["A1"].alignment = center

    ws.merge_cells("A2:G2")
    periode = f"{debut or 'Début'} → {fin or 'Fin'}"
    ws["A2"] = f"Période : {periode}   |   Vendeur : {login or 'Tous'}   |   Généré le {datetime.date.today()}"
    ws["A2"].font      = Font(size=10, color="546E7A")
    ws["A2"].alignment = center

    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 20

    # ---- En-têtes tableau ----
    headers = ["Date","Heure","Vendeur","Mode","Articles","Total (MAD)","Détail articles"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=4, column=col, value=h)
        cell.font      = blanc
        cell.fill      = orange
        cell.alignment = center
        cell.border    = thin
        ws.row_dimensions[4].height = 20

    # ---- Données ----
    total_global = 0
    for row_idx, v in enumerate(reversed(ventes), 5):
        nb_art   = sum(a["qte"] for a in v.get("articles",[]))
        detail   = " | ".join(f"{a['qte']}x {a['nom']}" for a in v.get("articles",[]))
        mode_lbl = MODES_PAIEMENT_LABELS.get(v.get("mode_paiement","especes"), v.get("mode_paiement",""))
        if v.get("mode_paiement") == "credit" and v.get("client_nom"):
            mode_lbl = f"Crédit ({v['client_nom']})"
        total_global += v["total"]
        fill = gris if row_idx % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")
        vals = [v["date"], v["heure"], v["vendeur"], mode_lbl, nb_art, v["total"], detail]
        for col, val in enumerate(vals, 1):
            cell = ws.cell(row=row_idx, column=col, value=val)
            cell.fill   = fill
            cell.border = thin
            cell.alignment = Alignment(vertical="center",
                                       horizontal="center" if col in (1,2,5) else "left")
            if col == 6:
                cell.number_format = '#,##0.00 "MAD"'
                cell.font = Font(bold=True, color="2E7D32")

    # ---- Total ----
    last_row = 4 + len(ventes) + 1
    ws.merge_cells(f"A{last_row}:E{last_row}")
    ws[f"A{last_row}"] = "TOTAL"
    ws[f"A{last_row}"].font      = Font(bold=True, size=12, color="FFFFFF")
    ws[f"A{last_row}"].fill      = PatternFill("solid", fgColor="2E7D32")
    ws[f"A{last_row}"].alignment = center
    ws[f"F{last_row}"] = total_global
    ws[f"F{last_row}"].font          = Font(bold=True, size=12, color="FFFFFF")
    ws[f"F{last_row}"].fill          = PatternFill("solid", fgColor="2E7D32")
    ws[f"F{last_row}"].number_format = '#,##0.00 "MAD"'
    ws[f"F{last_row}"].alignment     = center

    # ---- Répartition par mode de paiement ----
    rep = _repartition_modes(ventes)
    rep_row = last_row + 2
    ws.merge_cells(f"A{rep_row}:G{rep_row}")
    ws[f"A{rep_row}"] = "Répartition par mode de paiement"
    ws[f"A{rep_row}"].font      = Font(bold=True, size=12, color="FFFFFF")
    ws[f"A{rep_row}"].fill      = bleu
    ws[f"A{rep_row}"].alignment = center

    rep_labels = [("especes","💵 Espèces"),("tpe","💳 TPE/Carte"),("cheque","📄 Chèque"),("credit","🤝 Crédit")]
    for i, (key, lbl) in enumerate(rep_labels):
        r = rep_row + 1 + i
        ws[f"A{r}"] = lbl
        ws[f"A{r}"].font = bold11
        ws.merge_cells(f"A{r}:E{r}")
        ws[f"F{r}"] = rep.get(key, 0)
        ws[f"F{r}"].number_format = '#,##0.00 "MAD"'
        ws[f"F{r}"].font = bold11
        ws[f"F{r}"].alignment = center
        for c in ("A","F"):
            ws[f"{c}{r}"].border = thin

    # ---- Largeurs colonnes ----
    for col, width in [(1,14),(2,12),(3,18),(4,18),(5,10),(6,16),(7,60)]:
        ws.column_dimensions[get_column_letter(col)].width = width

    # ---- Feuille par vendeur ----
    vendeurs = {}
    for v in ventes:
        login_v = v.get("vendeur","Inconnu")
        vendeurs.setdefault(login_v, []).append(v)

    for vendeur_nom, vs in vendeurs.items():
        ws2 = wb.create_sheet(title=vendeur_nom[:30])
        ws2["A1"] = f"Ventes de : {vendeur_nom}"
        ws2["A1"].font = Font(bold=True, size=12, color="FFFFFF")
        ws2["A1"].fill = bleu
        ws2.merge_cells("A1:F1")
        ws2["A1"].alignment = center

        for col, h in enumerate(["Date","Heure","Mode","Articles","Total (MAD)","Détail"], 1):
            c = ws2.cell(row=3, column=col, value=h)
            c.font=blanc; c.fill=orange; c.alignment=center; c.border=thin

        total_v = 0
        for r, v in enumerate(reversed(vs), 4):
            nb  = sum(a["qte"] for a in v.get("articles",[]))
            det = " | ".join(f"{a['qte']}x {a['nom']}" for a in v.get("articles",[]))
            mode_lbl = MODES_PAIEMENT_LABELS.get(v.get("mode_paiement","especes"), v.get("mode_paiement",""))
            if v.get("mode_paiement") == "credit" and v.get("client_nom"):
                mode_lbl = f"Crédit ({v['client_nom']})"
            total_v += v["total"]
            for col, val in enumerate([v["date"],v["heure"],mode_lbl,nb,v["total"],det], 1):
                c = ws2.cell(row=r, column=col, value=val)
                c.border=thin
                if col==5: c.number_format='#,##0.00 "MAD"'; c.font=Font(bold=True,color="2E7D32")

        last = 3 + len(vs) + 1
        ws2.merge_cells(f"A{last}:D{last}")
        ws2[f"A{last}"] = "TOTAL"
        ws2[f"A{last}"].font = Font(bold=True,color="FFFFFF"); ws2[f"A{last}"].fill = PatternFill("solid",fgColor="2E7D32"); ws2[f"A{last}"].alignment=center
        ws2[f"E{last}"] = total_v
        ws2[f"E{last}"].font=Font(bold=True,color="FFFFFF"); ws2[f"E{last}"].fill=PatternFill("solid",fgColor="2E7D32"); ws2[f"E{last}"].number_format='#,##0.00 "MAD"'; ws2[f"E{last}"].alignment=center

        # ---- Répartition par mode pour ce vendeur ----
        rep_v = _repartition_modes(vs)
        rep_row = last + 2
        ws2.merge_cells(f"A{rep_row}:F{rep_row}")
        ws2[f"A{rep_row}"] = "Répartition par mode de paiement"
        ws2[f"A{rep_row}"].font = Font(bold=True,size=12,color="FFFFFF")
        ws2[f"A{rep_row}"].fill = bleu
        ws2[f"A{rep_row}"].alignment = center
        for i,(key,lbl) in enumerate([("especes","💵 Espèces"),("tpe","💳 TPE/Carte"),("cheque","📄 Chèque"),("credit","🤝 Crédit")]):
            rr = rep_row + 1 + i
            ws2[f"A{rr}"] = lbl
            ws2[f"A{rr}"].font = bold11
            ws2.merge_cells(f"A{rr}:D{rr}")
            ws2[f"E{rr}"] = rep_v.get(key,0)
            ws2[f"E{rr}"].number_format = '#,##0.00 "MAD"'
            ws2[f"E{rr}"].font = bold11
            ws2[f"E{rr}"].alignment = center
            for c in ("A","E"):
                ws2[f"{c}{rr}"].border = thin

        for col,w in [(1,14),(2,12),(3,18),(4,10),(5,16),(6,60)]:
            ws2.column_dimensions[get_column_letter(col)].width=w

    # ---- Sauvegarder en mémoire ----
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    nom_fichier = f"ventes_{debut or 'tout'}_{fin or 'tout'}.xlsx"
    return send_file(buf, as_attachment=True, download_name=nom_fichier,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---- Imprimer journal d'un vendeur ----
@app.route("/api/stats/imprimer", methods=["POST"])
@gerant_requis
def api_stats_imprimer():
    """Imprime le journal d'un vendeur sur l'imprimante client configurée."""
    body  = request.get_json()
    data  = charger_donnees()
    cfg   = data["config_ticket"]
    w     = cfg.get("largeur_ticket", 42)
    debut = body.get("debut","")
    fin   = body.get("fin","")
    login = body.get("login","")

    ventes = data["journal"]
    if login and login != "Tous":
        ventes = [v for v in ventes if v.get("login") == login]
    if debut: ventes = [v for v in ventes if v.get("date","") >= debut]
    if fin:   ventes = [v for v in ventes if v.get("date","") <= fin]

    if not ventes:
        return jsonify({"ok":False,"msg":"Aucune vente pour ces critères"})

    total = sum(v["total"] for v in ventes)
    icones_mode = {"especes":"💵","tpe":"💳","mixte":"💵+💳","cheque":"📄","credit":"🤝","table":"🪑"}

    # Largeurs colonnes adaptées à la largeur du papier
    col_total = 7
    col_mode  = 4
    col_heure = 5
    col_vendeur = max(w - col_total - col_mode - col_heure - 3, 6)  # 3 espaces séparateurs

    lignes = [
        "=" * w,
        "JOURNAL DES VENTES".center(w),
        cfg.get("nom_commerce","FastFood POS").center(w),
        "=" * w,
        f"Période : {debut or 'Début'} → {fin or 'Fin'}".center(w),
        f"Vendeur : {login or 'Tous'}".center(w),
        f"Imprimé le : {datetime.date.today()}".center(w),
        "=" * w,
        f"{'HEURE':<{col_heure}} {'VENDEUR':<{col_vendeur}} {'MODE':<{col_mode}} {'TOTAL':>{col_total}}",
        "-" * w,
    ]
    date_actuelle = None
    for v in reversed(ventes):
        if v.get("date") != date_actuelle:
            date_actuelle = v.get("date")
            lignes.append(f"--- {date_actuelle} ---".center(w))
        mode_icone = icones_mode.get(v.get("mode_paiement","especes"), "💵")
        lignes.append(f"{v['heure'][:col_heure]:<{col_heure}} {v['vendeur'][:col_vendeur]:<{col_vendeur}} {mode_icone:<{col_mode}} {v['total']:>{col_total}.2f}")
        if v.get("mode_paiement") == "credit" and v.get("client_nom"):
            lignes.append(f"   > Crédit : {v['client_nom']}"[:w])

    rep = _repartition_modes(ventes)
    nb_txt    = f"NB VENTES : {len(ventes)}"
    total_txt = f"TOTAL : {total:.2f} MAD"
    espace    = max(w - len(nb_txt) - len(total_txt), 1)
    lignes += [
        "=" * w,
        nb_txt + " " * espace + total_txt,
        "-" * w,
        "RÉPARTITION PAR MODE".center(w),
        "-" * w,
        f"{'💵 Espèces':<{w-12}} {rep['especes']:>10.2f} MAD",
        f"{'💳 TPE/Carte':<{w-12}} {rep['tpe']:>10.2f} MAD",
        f"{'📄 Chèque':<{w-12}} {rep['cheque']:>10.2f} MAD",
        f"{'🤝 Crédit':<{w-12}} {rep['credit']:>10.2f} MAD",
        "=" * w, "",
    ]

    # Trouver imprimante client active
    imp = next((i for i in data.get("imprimantes",[]) if i.get("type")=="client" and i.get("actif") and i.get("imprimante_win")), None)
    if not imp:
        return jsonify({"ok":False,"msg":"Aucune imprimante caisse configurée","ticket":"\n".join(lignes)})

    ok, msg = _imprimer_windows(imp["imprimante_win"], lignes, titre="Journal des ventes", cutter=imp.get('cutter',True), beep=imp.get('beep',False))
    return jsonify({"ok":ok,"msg":msg,"ticket":"\n".join(lignes)})

# ---- Configuration TPE ----
@app.route("/api/tpe/config", methods=["POST"])
@gerant_requis
def api_tpe_config():
    """Sauvegarde la configuration du TPE (terminal de paiement)."""
    body = request.get_json()
    data = charger_donnees()
    data["tpe"] = {
        "actif":        body.get("actif", False),
        "type":         body.get("type","ingenico"),   # ingenico | verifone | sumup | stripe
        "ip":           body.get("ip",""),
        "port":         body.get("port",""),
        "numero_serie": body.get("numero_serie",""),
        "mid":          body.get("mid",""),
        "description":  body.get("description",""),
    }
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/tpe/config", methods=["GET"])
@gerant_requis
def api_tpe_config_get():
    data = charger_donnees()
    return jsonify(data.get("tpe",{}))

@app.route("/api/tpe/test", methods=["POST"])
@gerant_requis
def api_tpe_test():
    """Test de connexion au TPE."""
    data = charger_donnees()
    tpe  = data.get("tpe",{})
    ip   = tpe.get("ip","")
    port = tpe.get("port","")
    if not ip:
        return jsonify({"ok":False,"msg":"Adresse IP du TPE non configurée"})
    try:
        import socket
        s = socket.create_connection((ip, int(port) if port else 9101), timeout=3)
        s.close()
        return jsonify({"ok":True,"msg":f"TPE joignable sur {ip}:{port}"})
    except Exception as e:
        return jsonify({"ok":False,"msg":str(e)})

# ---- Sauvegarde manuelle Excel ----
@app.route("/api/backup/excel")
@gerant_requis
def api_backup_excel():
    """Génère une sauvegarde Excel complète du jour."""
    debut = datetime.date.today().strftime("%Y-%m-%d")
    return redirect(f"/api/stats/excel?debut={debut}&fin={debut}&login=Tous")

@app.route("/api/stock")
@gerant_requis
def api_stock():
    data    = charger_donnees()
    alertes = []
    for cat, liste in data["catalogue"].items():
        for p in liste:
            alertes.append({
                "type":         "produit",
                "nom":          p["nom"],
                "categorie":    cat,
                "stock":        p.get("stock",0),
                "unite":        "unité",
                "alerte":       p.get("stock",0) <= SEUIL_ALERTE,
                "prix":         p.get("prix",0),
                "code_barre":   p.get("code_barre",""),
                "codes_barres": p.get("codes_barres",[]),
            })
    for ing in data.get("ingredients",[]):
        alertes.append({
            "type":      "ingredient",
            "nom":       ing["nom"],
            "categorie": "🥩 Matière première",
            "stock":     ing.get("stock",0),
            "unite":     ing.get("unite",""),
            "alerte":    ing.get("stock",0) <= ing.get("seuil_alerte",1),
            "prix":      0,
            "code_barre":"",
            "codes_barres":[],
        })
    return jsonify(sorted(alertes, key=lambda x: x["stock"]))

# =============================================================================
#  ROUTES — INGRÉDIENTS / MATIÈRES PREMIÈRES
# =============================================================================
@app.route("/api/ingredients")
@gerant_requis
def api_ingredients_liste():
    data = charger_donnees()
    return jsonify(data.get("ingredients",[]))

@app.route("/api/ingredient/ajouter", methods=["POST"])
@gerant_requis
def api_ingredient_ajouter():
    body = request.get_json()
    data = charger_donnees()
    ing  = {
        "id":           str(uuid.uuid4())[:8],
        "nom":          body.get("nom","").strip(),
        "categorie":    body.get("categorie",""),   # Viandes, Légumes, Épices…
        "stock":        float(body.get("stock",0)),
        "unite":        body.get("unite","kg"),     # kg, g, L, cl, unité, sachet
        "seuil_alerte": float(body.get("seuil_alerte",1)),
        "prix_unitaire":float(body.get("prix_unitaire",0)),  # Prix par unité
        "fournisseur":  body.get("fournisseur",""),
        "allergenes":   body.get("allergenes",[]),  # ["gluten","lait","fruits à coque"…]
    }
    if not ing["nom"]:
        return jsonify({"ok":False,"msg":"Nom obligatoire"})
    data.setdefault("ingredients",[]).append(ing)
    sauvegarder_donnees(data)
    return jsonify({"ok":True,"id":ing["id"]})

@app.route("/api/ingredient/modifier", methods=["POST"])
@gerant_requis
def api_ingredient_modifier():
    body = request.get_json()
    data = charger_donnees()
    ing_id = body.get("id","")
    for i, ing in enumerate(data.get("ingredients",[])):
        if ing["id"] == ing_id:
            data["ingredients"][i].update({
                "nom":           body.get("nom", ing["nom"]),
                "categorie":     body.get("categorie", ing.get("categorie","")),
                "stock":         float(body.get("stock", ing["stock"])),
                "unite":         body.get("unite", ing["unite"]),
                "seuil_alerte":  float(body.get("seuil_alerte", ing.get("seuil_alerte",1))),
                "prix_unitaire": float(body.get("prix_unitaire", ing.get("prix_unitaire",0))),
                "fournisseur":   body.get("fournisseur", ing.get("fournisseur","")),
                "allergenes":    body.get("allergenes", ing.get("allergenes",[])),
            })
            sauvegarder_donnees(data)
            return jsonify({"ok":True})
    return jsonify({"ok":False,"msg":"Ingrédient introuvable"})

@app.route("/api/ingredient/supprimer", methods=["POST"])
@gerant_requis
def api_ingredient_supprimer():
    ing_id = request.get_json().get("id","")
    data   = charger_donnees()
    data["ingredients"] = [i for i in data.get("ingredients",[]) if i["id"] != ing_id]
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/ingredient/approvisionnement", methods=["POST"])
@gerant_requis
def api_ingredient_approvisionnement():
    """Ajoute du stock à un ingrédient (livraison fournisseur)."""
    body    = request.get_json()
    ing_id  = body.get("id","")
    qte     = float(body.get("quantite",0))
    prix_pu = float(body.get("prix_unitaire",0))
    data    = charger_donnees()
    for ing in data.get("ingredients",[]):
        if ing["id"] == ing_id:
            ing["stock"] = round(ing.get("stock",0) + qte, 3)
            if prix_pu: ing["prix_unitaire"] = prix_pu
            # Enregistrer dans les achats
            data.setdefault("achats",[]).append({
                "date":        datetime.date.today().strftime("%Y-%m-%d"),
                "fournisseur": body.get("fournisseur", ing.get("fournisseur","")),
                "produit":     f"[MP] {ing['nom']}",
                "qte":         qte,
                "prix_unit":   prix_pu,
                "note":        f"Stock MP: {ing['stock']} {ing['unite']}",
            })
            sauvegarder_donnees(data)
            return jsonify({"ok":True,"nouveau_stock":ing["stock"],"unite":ing["unite"]})
    return jsonify({"ok":False,"msg":"Ingrédient introuvable"})

@app.route("/api/stock/mouvements")
@gerant_requis
def api_stock_mouvements():
    """Retourne l'historique des mouvements de stock MP."""
    data    = charger_donnees()
    mouvs   = [a for a in data.get("achats",[]) if a.get("produit","").startswith("[MP]")]
    return jsonify(list(reversed(mouvs)))



@app.route("/api/produit/ajouter", methods=["POST"])
@gerant_requis
def api_produit_ajouter():
    body = request.get_json()
    data = charger_donnees()
    cat  = body.get("categorie","")
    if cat not in data["catalogue"]:
        data["catalogue"][cat] = []
    nouveau = {
        "nom":          body.get("nom",""),
        "prix":         float(body.get("prix",0)),
        "prix_achat":   float(body.get("prix_achat",0)),
        "stock":        int(body.get("stock",10)),
        "couleur":      body.get("couleur","#FF8C00"),
        "code_barre":   body.get("code_barre",""),
        "codes_barres": body.get("codes_barres",[]),  # [{nom_variante, code, prix}]
        "tailles":      body.get("tailles",[]),
        "image":        body.get("image",""),
        "recette":      body.get("recette",[]),
        "allergenes":   body.get("allergenes",[]),  # ajout manuel, en complément de la recette
    }
    data["catalogue"][cat].append(nouveau)
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/produit/modifier", methods=["POST"])
@gerant_requis
def api_produit_modifier():
    body     = request.get_json()
    data     = charger_donnees()
    old_nom  = body.get("old_nom","")
    old_cat  = body.get("old_cat","")
    new_cat  = body.get("categorie", old_cat)

    _, idx, _ = trouver_produit(data, old_nom)
    if idx is None:
        return jsonify({"ok":False,"msg":"Produit introuvable"})

    ancien_produit = data["catalogue"][old_cat][idx] if old_cat in data["catalogue"] else {}
    nouveau = {
        "nom":          body.get("nom", old_nom),
        "prix":         float(body.get("prix",0)),
        "prix_achat":   float(body.get("prix_achat",0)),
        "stock":        int(body.get("stock",0)),
        "couleur":      body.get("couleur","#FF8C00"),
        "code_barre":   body.get("code_barre",""),
        "codes_barres": body.get("codes_barres",[]),  # [{nom_variante, code, prix}]
        "tailles":      body.get("tailles",[]),
        "image":        body.get("image",""),
        "recette":      body.get("recette",[]),
        "allergenes":   body.get("allergenes", ancien_produit.get("allergenes",[])),
    }

    if old_cat != new_cat:
        data["catalogue"][old_cat].pop(idx)
        data["catalogue"].setdefault(new_cat,[]).append(nouveau)
    else:
        data["catalogue"][old_cat][idx] = nouveau

    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/produit/supprimer", methods=["POST"])
@gerant_requis
def api_produit_supprimer():
    body = request.get_json()
    nom  = body.get("nom","")
    data = charger_donnees()
    cat, idx, _ = trouver_produit(data, nom)
    if idx is not None:
        data["catalogue"][cat].pop(idx)
        sauvegarder_donnees(data)
        return jsonify({"ok":True})
    return jsonify({"ok":False})

# ---- Import / export du catalogue via Excel ----
@app.route("/api/produits/modele_excel")
@gerant_requis
def api_produits_modele_excel():
    """Génère un modèle Excel vide (avec un exemple) à remplir pour
    importer des produits en masse."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        return jsonify({"ok":False,"msg":"openpyxl non installé — pip install openpyxl"}), 400

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Produits"

    entetes = ["Catégorie","Nom du produit","Prix de vente","Prix d'achat","Stock","Code barre"]
    ws.append(entetes)
    for i, _ in enumerate(entetes, 1):
        c = ws.cell(row=1, column=i)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", start_color="1A237E")
        c.alignment = Alignment(horizontal="center")

    exemples = [
        ["Épicerie",  "Farine Belle Vue 1kg", 7.50, 5.50, 80, "EP001"],
        ["Boissons",  "Coca-Cola 1L",         9.00, 6.50, 90, "BO003"],
    ]
    for row in exemples:
        ws.append(row)

    widths = [18, 32, 14, 14, 10, 16]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    notes = wb.create_sheet("Instructions")
    notes.append(["Comment remplir ce fichier"])
    notes["A1"].font = Font(bold=True, size=13)
    instructions = [
        "",
        "1 ligne = 1 produit. Ne modifiez pas les en-têtes (ligne 1) de l'onglet 'Produits'.",
        "",
        "Catégorie : nom du rayon (ex: Épicerie, Boissons...). S'il n'existe",
        "pas encore dans l'application, il sera créé automatiquement.",
        "",
        "Nom du produit : doit être unique. Si un produit du même nom",
        "existe déjà dans l'application, il sera MIS À JOUR (prix, stock,",
        "etc.) au lieu d'être dupliqué. Les autres produits déjà présents",
        "dans l'application ne sont jamais supprimés par l'import.",
        "",
        "Prix de vente / Prix d'achat : nombres (ex: 12.50). Le point ou la",
        "virgule sont acceptés.",
        "",
        "Stock : quantité initiale (nombre entier ou décimal).",
        "",
        "Code barre : optionnel, laissez vide si vous n'en avez pas.",
        "",
        "Une fois le fichier rempli, enregistrez-le puis importez-le depuis",
        "Gérant -> Produits -> '📥 Importer un fichier Excel'.",
    ]
    for ligne in instructions:
        notes.append([ligne])
    notes.column_dimensions["A"].width = 90

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="modele_import_produits.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route("/api/produits/importer_excel", methods=["POST"])
@gerant_requis
def api_produits_importer_excel():
    """Importe des produits depuis un fichier Excel (.xlsx). Les produits
    dont le nom correspond à un produit déjà existant sont MIS À JOUR ;
    les autres sont AJOUTÉS. Le reste du catalogue n'est jamais touché."""
    try:
        import openpyxl
    except ImportError:
        return jsonify({"ok":False,"msg":"openpyxl non installé — pip install openpyxl"}), 400

    fichier = request.files.get("fichier")
    if not fichier:
        return jsonify({"ok":False,"msg":"Aucun fichier reçu"})

    try:
        wb = openpyxl.load_workbook(fichier, data_only=True)
    except Exception as e:
        return jsonify({"ok":False,"msg":f"Fichier illisible : {e}"})

    ws = wb["Produits"] if "Produits" in wb.sheetnames else wb.worksheets[0]

    data = charger_donnees()
    nb_ajoutes = 0
    nb_modifies = 0
    erreurs = []

    lignes = list(ws.iter_rows(min_row=2, values_only=True))
    for i, row in enumerate(lignes, start=2):
        if row is None or all(v is None or str(v).strip()=="" for v in row):
            continue  # ligne vide, on ignore silencieusement

        cat  = str(row[0]).strip() if len(row)>0 and row[0] is not None else ""
        nom  = str(row[1]).strip() if len(row)>1 and row[1] is not None else ""
        if not cat or not nom:
            erreurs.append(f"Ligne {i} : catégorie ou nom manquant, ignorée")
            continue

        def _nombre(v, defaut=0):
            if v is None: return defaut
            if isinstance(v,(int,float)): return float(v)
            try:
                return float(str(v).strip().replace(",", "."))
            except ValueError:
                return defaut

        prix_vente = _nombre(row[2] if len(row)>2 else None, 0)
        prix_achat = _nombre(row[3] if len(row)>3 else None, 0)
        stock      = _nombre(row[4] if len(row)>4 else None, 0)
        code_barre = str(row[5]).strip() if len(row)>5 and row[5] is not None else ""

        if cat not in data["catalogue"]:
            data["catalogue"][cat] = []

        _, _, existant = trouver_produit(data, nom)
        if existant:
            existant["prix"]       = prix_vente
            existant["prix_achat"] = prix_achat
            existant["stock"]      = stock
            if code_barre: existant["code_barre"] = code_barre
            # Si le produit change de catégorie dans le fichier, le déplacer
            cat_actuelle, idx_actuel, _ = trouver_produit(data, nom)
            if cat_actuelle != cat:
                data["catalogue"][cat_actuelle].pop(idx_actuel)
                data["catalogue"][cat].append(existant)
            nb_modifies += 1
        else:
            data["catalogue"][cat].append({
                "nom": nom, "prix": prix_vente, "prix_achat": prix_achat,
                "stock": stock, "couleur": "#FF8C00", "code_barre": code_barre,
                "codes_barres": [], "tailles": [], "image": "", "recette": [],
            })
            nb_ajoutes += 1

    sauvegarder_donnees(data)
    return jsonify({
        "ok": True,
        "nb_ajoutes": nb_ajoutes,
        "nb_modifies": nb_modifies,
        "erreurs": erreurs,
    })

@app.route("/api/stock/modifier", methods=["POST"])
@gerant_requis
def api_stock_modifier():
    body = request.get_json()
    data = charger_donnees()
    _, idx, p = trouver_produit(data, body.get("nom",""))
    if p:
        p["stock"] = int(body.get("stock",0))
        sauvegarder_donnees(data)
        return jsonify({"ok":True})
    return jsonify({"ok":False})

@app.route("/api/categorie/ajouter", methods=["POST"])
@gerant_requis
def api_categorie_ajouter():
    nom  = request.get_json().get("nom","").strip()
    data = charger_donnees()
    if nom and nom not in data["catalogue"]:
        data["catalogue"][nom] = []
        sauvegarder_donnees(data)
        return jsonify({"ok":True})
    return jsonify({"ok":False,"msg":"Catégorie existe déjà ou nom vide"})

@app.route("/api/categorie/supprimer", methods=["POST"])
@gerant_requis
def api_categorie_supprimer():
    nom  = request.get_json().get("nom","").strip()
    data = charger_donnees()
    if nom in data["catalogue"]:
        del data["catalogue"][nom]
        sauvegarder_donnees(data)
        return jsonify({"ok":True})
    return jsonify({"ok":False})

@app.route("/api/achat/ajouter", methods=["POST"])
@gerant_requis
def api_achat_ajouter():
    body = request.get_json()
    data = charger_donnees()
    achat = {
        "date":        body.get("date", datetime.date.today().strftime("%Y-%m-%d")),
        "fournisseur": body.get("fournisseur",""),
        "produit":     body.get("produit",""),
        "qte":         float(body.get("qte",1)),
        "prix_unit":   float(body.get("prix_unit",0)),
        "note":        body.get("note",""),
    }
    data["achats"].append(achat)

    cump_info = None
    if body.get("maj_stock"):
        _, _, p = trouver_produit(data, achat["produit"])
        if p:
            stock_avant = p.get("stock", 0) or 0
            ancien_prix_achat = p.get("prix_achat", 0) or 0
            qte_achetee = achat["qte"]
            nouveau_prix_unit = achat["prix_unit"]

            # CUMP : Coût Unitaire Moyen Pondéré
            # nouveau_CUMP = (stock_avant*ancien_prix + qte_achetee*nouveau_prix) / (stock_avant+qte_achetee)
            # Si le produit n'avait pas encore de prix d'achat connu (0),
            # on ne dilue pas avec un stock à coût "inconnu" : le nouveau
            # prix d'achat devient directement le prix de cet achat.
            stock_total = stock_avant + qte_achetee
            if nouveau_prix_unit > 0:
                if ancien_prix_achat <= 0:
                    nouveau_cump = nouveau_prix_unit
                elif stock_total > 0:
                    nouveau_cump = (stock_avant * ancien_prix_achat + qte_achetee * nouveau_prix_unit) / stock_total
                else:
                    nouveau_cump = nouveau_prix_unit
                p["prix_achat"] = round(nouveau_cump, 4)
                cump_info = {
                    "ancien_prix_achat": round(ancien_prix_achat, 4),
                    "nouveau_prix_achat": round(p["prix_achat"], 4),
                    "stock_avant": stock_avant,
                    "stock_apres": round(stock_total, 3),
                }
            p["stock"] = round(stock_total, 3)

    sauvegarder_donnees(data)
    return jsonify({"ok":True, "cump":cump_info})

@app.route("/api/produit/prix_achat_suggere")
@gerant_requis
def api_produit_prix_achat_suggere():
    """Suggère un prix d'achat pour un produit donné, basé sur l'historique
    des achats : retourne le prix d'achat (CUMP) actuel du produit, ainsi
    que le prix payé lors du DERNIER achat de ce produit (toutes
    fournisseurs ou pour un fournisseur donné)."""
    nom = request.args.get("produit","").strip()
    fournisseur = request.args.get("fournisseur","").strip()
    if not nom:
        return jsonify({"ok":False,"msg":"Produit manquant"})

    data = charger_donnees()
    _, _, p = trouver_produit(data, nom)
    prix_achat_actuel = p.get("prix_achat", 0) if p else 0

    # Chercher le dernier achat de ce produit (filtré par fournisseur si fourni)
    achats = [a for a in data.get("achats", []) if a.get("produit","") == nom]
    if fournisseur:
        achats_fourn = [a for a in achats if a.get("fournisseur","") == fournisseur]
        if achats_fourn:
            achats = achats_fourn

    dernier_achat = None
    if achats:
        # Trier par date puis par ordre d'ajout (les plus récents en dernier dans la liste)
        achats_tries = sorted(achats, key=lambda a: a.get("date",""))
        dernier_achat = achats_tries[-1]

    return jsonify({
        "ok": True,
        "prix_achat_actuel": round(prix_achat_actuel, 4) if prix_achat_actuel else 0,
        "dernier_prix_achat": round(dernier_achat["prix_unit"], 4) if dernier_achat else None,
        "dernier_fournisseur": dernier_achat.get("fournisseur","") if dernier_achat else "",
        "dernier_date": dernier_achat.get("date","") if dernier_achat else "",
    })

@app.route("/api/fournisseur/ajouter", methods=["POST"])
@gerant_requis
def api_fournisseur_ajouter():
    body = request.get_json()
    data = charger_donnees()
    fournisseur = {
        "id":        str(uuid.uuid4())[:8],
        "nom":       body.get("nom",""),
        "telephone": body.get("telephone",""),
        "email":     body.get("email",""),
        "adresse":   body.get("adresse",""),
        "note":      body.get("note",""),
    }
    data["fournisseurs"].append(fournisseur)
    sauvegarder_donnees(data)
    return jsonify({"ok":True,"fournisseur":fournisseur})

@app.route("/api/fournisseur/supprimer", methods=["POST"])
@gerant_requis
def api_fournisseur_supprimer():
    body = request.get_json()
    fid  = body.get("id","")
    data = charger_donnees()
    avant = len(data.get("fournisseurs", []))
    data["fournisseurs"] = [f for f in data.get("fournisseurs",[]) if f.get("id") != fid]
    if len(data["fournisseurs"]) == avant:
        return jsonify({"ok":False,"msg":"Fournisseur introuvable"})
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

# =============================================================================
#  CHÈQUES FOURNISSEURS
# =============================================================================
@app.route("/api/cheques_fournisseurs")
@gerant_requis
def api_cheques_fournisseurs_liste():
    data = charger_donnees()
    return jsonify(data.get("cheques_fournisseurs", []))

@app.route("/api/cheques_fournisseurs/ajouter", methods=["POST"])
@gerant_requis
def api_cheques_fournisseurs_ajouter():
    body = request.get_json()
    fournisseur = body.get("fournisseur","").strip()
    numero      = body.get("numero","").strip()
    montant     = float(body.get("montant", 0))
    if not fournisseur:
        return jsonify({"ok":False,"msg":"Le fournisseur est obligatoire"})
    if not numero:
        return jsonify({"ok":False,"msg":"Le numéro de chèque est obligatoire"})
    if montant <= 0:
        return jsonify({"ok":False,"msg":"Montant invalide"})

    data = charger_donnees()
    data.setdefault("cheques_fournisseurs", [])
    cheque = {
        "id":              str(uuid.uuid4())[:8],
        "fournisseur":     fournisseur,
        "numero":          numero,
        "montant":         round(montant, 2),
        "date_emission":   body.get("date_emission", datetime.date.today().strftime("%Y-%m-%d")),
        "date_echeance":   body.get("date_echeance",""),
        "statut":          "en_attente",  # en_attente | encaisse
        "note":            body.get("note","").strip(),
        "cree_par":        session["user"]["nom"],
    }
    data["cheques_fournisseurs"].append(cheque)
    sauvegarder_donnees(data)
    return jsonify({"ok":True,"cheque":cheque})

@app.route("/api/cheques_fournisseurs/statut", methods=["POST"])
@gerant_requis
def api_cheques_fournisseurs_statut():
    """Bascule un chèque entre 'en_attente' et 'encaisse'."""
    body = request.get_json()
    cid  = body.get("id","")
    statut = body.get("statut","")
    if statut not in ("en_attente","encaisse"):
        return jsonify({"ok":False,"msg":"Statut invalide"})
    data = charger_donnees()
    for ch in data.get("cheques_fournisseurs", []):
        if ch["id"] == cid:
            ch["statut"] = statut
            sauvegarder_donnees(data)
            return jsonify({"ok":True})
    return jsonify({"ok":False,"msg":"Chèque introuvable"})

@app.route("/api/cheques_fournisseurs/modifier", methods=["POST"])
@gerant_requis
def api_cheques_fournisseurs_modifier():
    body = request.get_json()
    cid  = body.get("id","")
    data = charger_donnees()
    for ch in data.get("cheques_fournisseurs", []):
        if ch["id"] == cid:
            ch["fournisseur"]   = body.get("fournisseur", ch["fournisseur"]).strip()
            ch["numero"]        = body.get("numero", ch["numero"]).strip()
            ch["montant"]       = round(float(body.get("montant", ch["montant"])), 2)
            ch["date_emission"] = body.get("date_emission", ch["date_emission"])
            ch["date_echeance"] = body.get("date_echeance", ch["date_echeance"])
            ch["note"]          = body.get("note", ch.get("note","")).strip()
            sauvegarder_donnees(data)
            return jsonify({"ok":True})
    return jsonify({"ok":False,"msg":"Chèque introuvable"})

@app.route("/api/cheques_fournisseurs/supprimer", methods=["POST"])
@gerant_requis
def api_cheques_fournisseurs_supprimer():
    body = request.get_json()
    cid  = body.get("id","")
    data = charger_donnees()
    data["cheques_fournisseurs"] = [ch for ch in data.get("cheques_fournisseurs",[]) if ch["id"] != cid]
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

# =============================================================================
#  MODULE LIVREURS — chargement camionnette via la caisse, GPS, performance
# =============================================================================
def _livreur_nom(data, login):
    return data.get("utilisateurs",{}).get(login,{}).get("nom", login)

@app.route("/api/livreurs/liste")
@login_requis
def api_livreurs_liste():
    """Liste des comptes ayant le rôle 'livreur'."""
    data = charger_donnees()
    livreurs = [
        {"login": login, "nom": u.get("nom", login)}
        for login, u in data.get("utilisateurs", {}).items()
        if u.get("role") == "livreur"
    ]
    return jsonify({"ok":True, "livreurs": livreurs})

# ---- Stock camionnette (alimenté automatiquement par les ventes "Charger camionnette") ----
@app.route("/api/livreurs/stock/<login>")
@livreur_requis
def api_livreurs_stock(login):
    """Stock camionnette d'un livreur (consultable par lui-même ou par le gérant)."""
    if session["user"].get("role") == "livreur" and session["user"]["login"] != login:
        return jsonify({"error":"Accès refusé"}), 403
    data = charger_donnees()
    return jsonify({
        "ok": True,
        "stock": data.get("livreurs_stock", {}).get(login, []),
        "solde_du": data.get("livreurs_soldes", {}).get(login, 0),
    })

# ---- Vente en tournée (suivi personnel du livreur, sans impact sur le CA) ----
@app.route("/api/livreur/vente", methods=["POST"])
@livreur_requis
def api_livreur_vente():
    """Le livreur enregistre une vente effectuée sur le terrain. Vend au
    prix indiqué dans sa camionnette (prix catalogue figé au moment du
    chargement). Décrémente son stock camionnette et l'ajoute à son
    journal de tournée personnel — UNIQUEMENT POUR SUIVI : le CA a déjà
    été comptabilisé au moment du chargement de la camionnette par le
    gérant, donc cette vente ne touche PAS au journal général."""
    if session["user"].get("role") != "livreur":
        return jsonify({"ok":False,"msg":"Réservé aux livreurs"}), 403

    login = session["user"]["login"]
    body  = request.get_json()
    nom   = body.get("produit","").strip()
    try:
        qte = float(body.get("qte", 1))
    except (TypeError, ValueError):
        qte = 1
    mode_paiement = body.get("mode_paiement","especes")
    if mode_paiement not in ("especes","tpe","cheque","credit"):
        mode_paiement = "especes"
    client_nom = body.get("client_nom","").strip()

    if qte <= 0:
        return jsonify({"ok":False,"msg":"Quantité invalide"})

    data = charger_donnees()
    stock_livreur = data.setdefault("livreurs_stock", {}).setdefault(login, [])
    item = next((s for s in stock_livreur if s["nom"] == nom), None)
    if not item:
        return jsonify({"ok":False,"msg":"Ce produit n'est pas dans votre camionnette"})
    if qte > item["qte"]:
        return jsonify({"ok":False,"msg":f"Stock insuffisant dans la camionnette ({item['qte']} restant)"})

    prix  = item["prix"]
    total = round(prix * qte, 2)

    # Décrémenter le stock camionnette
    item["qte"] = round(item["qte"] - qte, 3)
    if item["qte"] <= 0:
        stock_livreur.remove(item)

    vente = {
        "id":            str(uuid.uuid4())[:8],
        "date":          datetime.date.today().strftime("%Y-%m-%d"),
        "heure":         datetime.datetime.now().strftime("%H:%M:%S"),
        "produit":       nom,
        "qte":           round(qte,3),
        "prix":          prix,
        "total":         total,
        "mode_paiement": mode_paiement,
        "client_nom":    client_nom,
    }
    data.setdefault("livreurs_tournee", {}).setdefault(login, []).append(vente)
    sauvegarder_donnees(data)
    return jsonify({"ok":True, "vente":vente, "stock_restant": stock_livreur})

# ---- Journal de tournée personnel (suivi du livreur) ----
@app.route("/api/livreur/tournee")
@livreur_requis
def api_livreur_tournee():
    """Journal des ventes enregistrées par le livreur sur sa session,
    filtrable par date. Un livreur ne voit que son propre journal ; le
    gérant peut consulter celui de n'importe quel livreur."""
    data  = charger_donnees()
    login = request.args.get("login","")
    debut = request.args.get("debut")
    fin   = request.args.get("fin")

    if session["user"].get("role") == "livreur":
        login = session["user"]["login"]
    if not login:
        return jsonify({"ok":False,"msg":"Livreur non spécifié"})

    ventes = data.get("livreurs_tournee", {}).get(login, [])
    if debut: ventes = [v for v in ventes if v.get("date","") >= debut]
    if fin:   ventes = [v for v in ventes if v.get("date","") <= fin]

    total = round(sum(v["total"] for v in ventes), 2)
    repartition = {"especes":0.0,"tpe":0.0,"cheque":0.0,"credit":0.0}
    for v in ventes:
        mp = v.get("mode_paiement","especes")
        if mp in repartition: repartition[mp] += v["total"]
    for k in repartition: repartition[k] = round(repartition[k],2)

    return jsonify({
        "ok": True,
        "ventes": list(reversed(ventes)),
        "total": total,
        "repartition": repartition,
        "nb": len(ventes),
    })

# ---- Récap de la tournée en cours (livreur) ----
@app.route("/api/livreur/recap")
@livreur_requis
def api_livreur_recap():
    """Récapitulatif pour le livreur connecté : stock restant à vendre
    (avec sa valeur), et total encaissé aujourd'hui par mode de paiement
    (suivi personnel — ne reflète pas le CA du gérant, déjà comptabilisé
    au chargement)."""
    if session["user"].get("role") != "livreur":
        return jsonify({"ok":False,"msg":"Réservé aux livreurs"}), 403
    login = session["user"]["login"]
    data = charger_donnees()

    stock_restant = data.get("livreurs_stock", {}).get(login, [])
    valeur_stock_restant = round(sum(s["qte"]*s["prix"] for s in stock_restant), 2)

    today = datetime.date.today().strftime("%Y-%m-%d")
    ventes_jour = [v for v in data.get("livreurs_tournee", {}).get(login, []) if v.get("date")==today]
    total_jour = round(sum(v["total"] for v in ventes_jour), 2)
    repartition = {"especes":0.0,"tpe":0.0,"cheque":0.0,"credit":0.0}
    for v in ventes_jour:
        mp = v.get("mode_paiement","especes")
        if mp in repartition: repartition[mp] += v["total"]
    for k in repartition: repartition[k] = round(repartition[k],2)

    return jsonify({
        "ok": True,
        "stock_restant": stock_restant,
        "valeur_stock_restant": valeur_stock_restant,
        "solde_du": data.get("livreurs_soldes", {}).get(login, 0),
        "nb_ventes_jour": len(ventes_jour),
        "total_jour": total_jour,
        "repartition_jour": repartition,
    })

# ---- Soldes dus par les livreurs (suivi type "crédit") ----
@app.route("/api/livreurs/soldes")
@gerant_requis
def api_livreurs_soldes():
    """Montant total que chaque livreur doit remettre au gérant (cumul des
    ventes 'Charger camionnette' non encore réglées)."""
    data = charger_donnees()
    soldes = data.get("livreurs_soldes", {})
    resultat = []
    for login, u in data.get("utilisateurs", {}).items():
        if u.get("role") != "livreur":
            continue
        resultat.append({
            "login": login,
            "nom": u.get("nom", login),
            "solde_du": round(soldes.get(login, 0), 2),
            "stock": data.get("livreurs_stock", {}).get(login, []),
        })
    return jsonify({"ok":True, "livreurs":resultat})

@app.route("/api/livreurs/solde/regler", methods=["POST"])
@gerant_requis
def api_livreurs_solde_regler():
    """Le gérant constate que le livreur a remis l'argent dû : remet son
    solde à zéro (ou le diminue d'un montant partiel)."""
    body = request.get_json()
    login = body.get("livreur_login","")
    montant = body.get("montant")  # si absent, règle la totalité

    data = charger_donnees()
    if login not in data.get("utilisateurs", {}) or data["utilisateurs"][login].get("role") != "livreur":
        return jsonify({"ok":False,"msg":"Livreur introuvable"})

    soldes = data.setdefault("livreurs_soldes", {})
    solde_actuel = soldes.get(login, 0)

    if montant is None:
        nouveau_solde = 0
    else:
        try:
            montant = float(montant)
        except (TypeError, ValueError):
            return jsonify({"ok":False,"msg":"Montant invalide"})
        nouveau_solde = round(solde_actuel - montant, 2)
        if nouveau_solde < 0:
            nouveau_solde = 0

    soldes[login] = nouveau_solde

    # Enregistrer le mouvement (entrée d'espèces en caisse, comme un
    # remboursement client)
    montant_regle = round(solde_actuel - nouveau_solde, 2)
    if montant_regle > 0:
        data.setdefault("mouvements_caisse", []).append({
            "id":    str(uuid.uuid4())[:8],
            "date":  datetime.date.today().strftime("%Y-%m-%d"),
            "heure": datetime.datetime.now().strftime("%H:%M:%S"),
            "type":  "entree",
            "montant": montant_regle,
            "motif": f"Remise camionnette — {_livreur_nom(data, login)}",
            "vendeur": session["user"]["nom"],
        })

    sauvegarder_donnees(data)
    return jsonify({"ok":True, "solde_du": nouveau_solde, "montant_regle": montant_regle})

# ---- GPS ----
@app.route("/api/livreur/position", methods=["POST"])
@livreur_requis
def api_livreur_position():
    """Le livreur partage sa position GPS (envoyée périodiquement par le
    navigateur de son téléphone)."""
    if session["user"].get("role") != "livreur":
        return jsonify({"ok":False,"msg":"Réservé aux livreurs"}), 403
    login = session["user"]["login"]
    body  = request.get_json()
    try:
        lat = float(body.get("lat"))
        lng = float(body.get("lng"))
    except (TypeError, ValueError):
        return jsonify({"ok":False,"msg":"Coordonnées invalides"})

    data = charger_donnees()
    data.setdefault("livreurs_positions", {})[login] = {
        "lat": lat, "lng": lng,
        "date": datetime.date.today().strftime("%Y-%m-%d"),
        "heure": datetime.datetime.now().strftime("%H:%M:%S"),
    }
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/livreurs/positions")
@gerant_requis
def api_livreurs_positions():
    """Dernières positions GPS connues de tous les livreurs."""
    data = charger_donnees()
    positions = data.get("livreurs_positions", {})
    resultat = []
    for login, pos in positions.items():
        resultat.append({
            "login": login,
            "nom": _livreur_nom(data, login),
            **pos,
        })
    return jsonify({"ok":True, "positions":resultat})

# ---- Journal des ventes "Charger camionnette" ----
@app.route("/api/livreurs/journal")
@livreur_requis
def api_livreurs_journal():
    """Liste des ventes enregistrées en caisse avec le mode de paiement
    'livreur', filtrable par livreur/date. Un livreur ne voit que ses
    propres ventes ; le gérant peut tout voir."""
    data  = charger_donnees()
    login = request.args.get("login","")
    debut = request.args.get("debut")
    fin   = request.args.get("fin")

    if session["user"].get("role") == "livreur":
        login = session["user"]["login"]

    ventes = [v for v in data.get("journal", []) if v.get("mode_paiement") == "livreur"]
    if login: ventes = [v for v in ventes if v.get("livreur_login")==login]
    if debut: ventes = [v for v in ventes if v.get("date","") >= debut]
    if fin:   ventes = [v for v in ventes if v.get("date","") <= fin]

    total = round(sum(v["total"] for v in ventes), 2)
    return jsonify({
        "ok": True,
        "ventes": list(reversed(ventes)),
        "total": total,
        "nb": len(ventes),
    })

# ---- Performance / évaluation des livreurs (Gérant / Super Admin) ----
@app.route("/api/livreurs/performance")
@gerant_requis
def api_livreurs_performance():
    """Tableau de bord de performance des livreurs sur une période :
    nombre de chargements (ventes 'Charger camionnette'), CA généré par
    livreur, panier moyen, et répartition par jour pour visualiser
    l'évolution dans le temps."""
    data  = charger_donnees()
    debut = request.args.get("debut")
    fin   = request.args.get("fin")

    ventes = [v for v in data.get("journal", []) if v.get("mode_paiement") == "livreur"]
    if debut: ventes = [v for v in ventes if v.get("date","") >= debut]
    if fin:   ventes = [v for v in ventes if v.get("date","") <= fin]

    par_livreur = {}
    for v in ventes:
        login = v.get("livreur_login","")
        entry = par_livreur.setdefault(login, {
            "login": login,
            "nom": v.get("livreur_nom") or _livreur_nom(data, login),
            "nb_chargements": 0, "total_ca": 0.0,
            "par_jour": {},
        })
        entry["nb_chargements"] += 1
        entry["total_ca"] += v["total"]

        jour = entry["par_jour"].setdefault(v["date"], {"nb":0, "total_ca":0.0})
        jour["nb"] += 1
        jour["total_ca"] += v["total"]

    resultat = []
    for entry in par_livreur.values():
        entry["total_ca"] = round(entry["total_ca"], 2)
        entry["panier_moyen"] = round(entry["total_ca"] / entry["nb_chargements"], 2) if entry["nb_chargements"] else 0
        # Évolution par jour, triée chronologiquement
        jours_tries = sorted(entry["par_jour"].items())
        entry["evolution"] = [
            {"date":d, "nb":j["nb"], "total_ca":round(j["total_ca"],2)}
            for d,j in jours_tries
        ]
        del entry["par_jour"]
        entry["solde_du"] = round(data.get("livreurs_soldes",{}).get(entry["login"], 0), 2)
        resultat.append(entry)

    resultat.sort(key=lambda e: -e["total_ca"])
    return jsonify({"ok":True, "livreurs":resultat})

# ---- Bons de commande (livreur -> client) ----
@app.route("/api/livreur/bon_commande", methods=["POST"])
@livreur_requis
def api_livreur_bon_commande_creer():
    """Le livreur crée un bon de commande pour un client à partir de tout
    le catalogue magasin. Ce bon est un document à préparer/livrer plus
    tard : il NE décrémente AUCUN stock et NE crée AUCUNE vente/CA."""
    if session["user"].get("role") != "livreur":
        return jsonify({"ok":False,"msg":"Réservé aux livreurs"}), 403

    body = request.get_json()
    panier = body.get("panier", [])  # [{nom, prix, qte}]
    client_id  = body.get("client_id","")
    client_nom = body.get("client_nom","").strip()
    note       = body.get("note","").strip()

    if not panier:
        return jsonify({"ok":False,"msg":"Le panier est vide"})
    if not client_id and not client_nom:
        return jsonify({"ok":False,"msg":"Sélectionnez ou indiquez un client"})

    data = charger_donnees()
    client_tel = ""
    if client_id:
        client = next((c for c in data.get("clients",[]) if c["id"]==client_id), None)
        if client:
            client_nom = client["nom"]
            client_tel = client.get("telephone","")

    articles = []
    total = 0
    for item in panier:
        try:
            qte  = float(item.get("qte", 1))
            prix = float(item.get("prix", 0))
        except (TypeError, ValueError):
            continue
        if qte <= 0:
            continue
        sous_total = round(prix*qte, 2)
        articles.append({"nom":item.get("nom",""), "qte":round(qte,3), "prix":prix, "sous_total":sous_total})
        total += sous_total

    if not articles:
        return jsonify({"ok":False,"msg":"Aucun article valide"})

    bon = {
        "id":            str(uuid.uuid4())[:8],
        "date":          datetime.date.today().strftime("%Y-%m-%d"),
        "heure":         datetime.datetime.now().strftime("%H:%M:%S"),
        "livreur_login": session["user"]["login"],
        "livreur_nom":   session["user"]["nom"],
        "client_id":     client_id,
        "client_nom":    client_nom,
        "client_tel":    client_tel,
        "articles":      articles,
        "total":         round(total, 2),
        "statut":        "en_attente",  # en_attente | livre
        "note":          note,
    }
    data.setdefault("bons_commande", []).append(bon)
    sauvegarder_donnees(data)
    return jsonify({"ok":True, "bon":bon})

@app.route("/api/livreur/bons_commande")
@livreur_requis
def api_livreur_bons_commande_liste():
    """Liste des bons de commande. Un livreur ne voit que les siens ; le
    gérant peut tout voir ou filtrer par livreur/statut."""
    data  = charger_donnees()
    login = request.args.get("login","")
    statut = request.args.get("statut","")

    if session["user"].get("role") == "livreur":
        login = session["user"]["login"]

    bons = data.get("bons_commande", [])
    if login:  bons = [b for b in bons if b.get("livreur_login")==login]
    if statut: bons = [b for b in bons if b.get("statut")==statut]

    return jsonify({"ok":True, "bons": list(reversed(bons))})

@app.route("/api/livreurs/bon_commande/statut", methods=["POST"])
@livreur_requis
def api_bon_commande_statut():
    """Change le statut d'un bon de commande (en_attente <-> livre).
    Accessible par le livreur qui l'a créé ou par le gérant."""
    body = request.get_json()
    bon_id = body.get("id","")
    statut = body.get("statut","")
    if statut not in ("en_attente","livre"):
        return jsonify({"ok":False,"msg":"Statut invalide"})

    data = charger_donnees()
    bon = next((b for b in data.get("bons_commande",[]) if b["id"]==bon_id), None)
    if not bon:
        return jsonify({"ok":False,"msg":"Bon de commande introuvable"})

    if session["user"].get("role") == "livreur" and bon["livreur_login"] != session["user"]["login"]:
        return jsonify({"error":"Accès refusé"}), 403

    bon["statut"] = statut
    sauvegarder_donnees(data)
    return jsonify({"ok":True, "bon":bon})

# =============================================================================
#  ASSISTANT (moteur de règles — sans IA externe, 100% local et gratuit)
# =============================================================================
import re as _re

def _periode_depuis_texte(texte):
    """Détecte une période dans le texte ('aujourd'hui', 'hier', 'cette
    semaine', 'ce mois', 'le mois dernier'...) et renvoie (debut, fin,
    libelle) au format YYYY-MM-DD, ou (None, None, 'toute la période')."""
    t = texte.lower()
    today = datetime.date.today()

    if "aujourd" in t or "aujourdhui" in t:
        return today.isoformat(), today.isoformat(), "aujourd'hui"
    if "hier" in t:
        hier = today - datetime.timedelta(days=1)
        return hier.isoformat(), hier.isoformat(), "hier"
    if "cette semaine" in t or "semaine derni" not in t and "la semaine" in t:
        debut = today - datetime.timedelta(days=today.weekday())
        return debut.isoformat(), today.isoformat(), "cette semaine"
    if "semaine derni" in t:
        fin_sem_actuelle = today - datetime.timedelta(days=today.weekday())
        debut = fin_sem_actuelle - datetime.timedelta(days=7)
        fin = fin_sem_actuelle - datetime.timedelta(days=1)
        return debut.isoformat(), fin.isoformat(), "la semaine dernière"
    if "mois dernier" in t:
        premier_jour_mois_actuel = today.replace(day=1)
        fin = premier_jour_mois_actuel - datetime.timedelta(days=1)
        debut = fin.replace(day=1)
        return debut.isoformat(), fin.isoformat(), "le mois dernier"
    if "ce mois" in t or "mois" in t:
        debut = today.replace(day=1)
        return debut.isoformat(), today.isoformat(), "ce mois"
    if "cette année" in t or "cette annee" in t:
        debut = today.replace(month=1, day=1)
        return debut.isoformat(), today.isoformat(), "cette année"
    return None, None, "toute la période"

def _ventes_periode(data, debut, fin):
    ventes = data.get("journal", [])
    if debut: ventes = [v for v in ventes if v.get("date","") >= debut]
    if fin:   ventes = [v for v in ventes if v.get("date","") <= fin]
    return ventes

def _chercher_produits(data, q):
    """Recherche floue (sous-chaîne, insensible à la casse/accents) de
    produits par nom. Renvoie [(cat, produit), ...]."""
    def _norm(s):
        s = s.lower()
        for a,b in [("é","e"),("è","e"),("ê","e"),("à","a"),("ô","o"),("î","i"),("ç","c"),("û","u")]:
            s = s.replace(a,b)
        return s
    qn = _norm(q)
    resultats = []
    for cat, produits in data.get("catalogue", {}).items():
        for p in produits:
            if qn in _norm(p["nom"]):
                resultats.append((cat, p))
    return resultats

@app.route("/api/assistant/poser_question", methods=["POST"])
@gerant_requis
def api_assistant_poser_question():
    """Moteur de règles local (sans IA externe) qui interprète une
    question/commande en français et répond à partir des données réelles
    de l'application. Ne modifie JAMAIS les données directement — pour
    toute action, renvoie une 'action_proposee' que le gérant doit
    confirmer via /api/assistant/executer_action."""
    body  = request.get_json()
    q     = (body.get("question") or "").strip()
    ql    = q.lower()
    data  = charger_donnees()

    if not q:
        return jsonify({"ok":True, "type":"texte", "reponse":"Posez-moi une question, par exemple : « quel est le CA d'aujourd'hui ? »"})

    # ---- 1. ACTIONS (toujours proposées, jamais exécutées directement) ----
    # Ajuster le stock : "ajoute 10 Coca au stock", "retire 5 unités de X", "mets le stock de X à 20"
    m = _re.search(r"(?:mets?|fixe)\s+le\s+stock\s+de\s+(.+?)\s+(?:à|a)\s+(\d+(?:[.,]\d+)?)", ql)
    if m:
        nom_q, valeur = m.group(1).strip(), float(m.group(2).replace(",","."))
        candidats = _chercher_produits(data, nom_q)
        if not candidats:
            return jsonify({"ok":True,"type":"texte","reponse":f"Je ne trouve aucun produit correspondant à « {nom_q} »."})
        cat, p = candidats[0]
        return jsonify({"ok":True, "type":"action_proposee",
            "reponse": f"Voulez-vous fixer le stock de « {p['nom']} » (actuellement {p['stock']}) à {valeur} ?",
            "action": {"type":"set_stock", "nom":p["nom"], "valeur":valeur}})

    m = _re.search(r"(ajoute|retire)\s+(\d+(?:[.,]\d+)?)\s+(?:unit[ée]s?\s+(?:de|d')\s+|de\s+|d')?(.+?)(?:\s+au\s+stock|\s+du\s+stock|$)", ql)
    if m:
        verbe, qte_s, nom_q = m.group(1), m.group(2), m.group(3).strip()
        qte = float(qte_s.replace(",","."))
        candidats = _chercher_produits(data, nom_q)
        if not candidats:
            return jsonify({"ok":True,"type":"texte","reponse":f"Je ne trouve aucun produit correspondant à « {nom_q} »."})
        cat, p = candidats[0]
        delta = qte if verbe=="ajoute" else -qte
        nouveau = p["stock"] + delta
        return jsonify({"ok":True, "type":"action_proposee",
            "reponse": f"Voulez-vous {'ajouter' if verbe=='ajoute' else 'retirer'} {qte} unité(s) {'à' if verbe=='ajoute' else 'de'} « {p['nom']} » ? Stock actuel : {p['stock']} → nouveau stock : {nouveau}.",
            "action": {"type":"set_stock", "nom":p["nom"], "valeur":nouveau}})

    # Régler le solde d'un livreur : "règle le solde de X", "marque le solde de X comme payé"
    m = _re.search(r"r[èe]gle(?:r)?\s+le\s+solde\s+(?:de|du livreur)\s+(.+)", ql)
    if m:
        nom_q = m.group(1).strip()
        def _norm_txt(s):
            s = s.lower()
            for a,b in [("é","e"),("è","e"),("ê","e"),("à","a"),("ô","o"),("î","i"),("ç","c"),("û","u")]:
                s = s.replace(a,b)
            return s
        nom_qn = _norm_txt(nom_q)
        livreurs = [(login,u) for login,u in data.get("utilisateurs",{}).items() if u.get("role")=="livreur"]
        match = next((  (login,u) for login,u in livreurs if nom_qn in _norm_txt(u.get("nom",""))), None)
        if not match:
            return jsonify({"ok":True,"type":"texte","reponse":f"Je ne trouve aucun livreur correspondant à « {nom_q} »."})
        login, u = match
        solde = data.get("livreurs_soldes",{}).get(login, 0)
        if solde <= 0:
            return jsonify({"ok":True,"type":"texte","reponse":f"{u['nom']} n'a aucun solde dû actuellement."})
        return jsonify({"ok":True, "type":"action_proposee",
            "reponse": f"Voulez-vous marquer le solde de {u['nom']} ({solde:.2f} MAD) comme réglé ?",
            "action": {"type":"regler_solde_livreur", "login":login, "nom":u["nom"], "montant":solde}})

    # ---- 2. ALERTE STOCK BAS (doit être vérifié avant la recherche produit générique) ----
    if "stock bas" in ql or "rupture" in ql or "stock faible" in ql or ("stock" in ql and ("alerte" in ql or "faible" in ql)):
        seuil = 5
        m2 = _re.search(r"(?:sous|moins de|<)\s*(\d+)", ql)
        if m2: seuil = int(m2.group(1))
        bas = []
        for cat, produits in data.get("catalogue", {}).items():
            for p in produits:
                if p["stock"] <= seuil:
                    bas.append((cat, p))
        if not bas:
            return jsonify({"ok":True,"type":"texte","reponse":f"Aucun produit avec un stock ≤ {seuil}. Tout va bien !"})
        bas.sort(key=lambda x: x[1]["stock"])
        liste = "\n".join(f"• {p['nom']} ({cat}) — {p['stock']} restant(s)" for cat,p in bas[:20])
        return jsonify({"ok":True, "type":"texte",
            "reponse": f"{len(bas)} produit(s) en stock bas (≤{seuil}) :\n{liste}"})

    # ---- 3. RECHERCHE PRODUIT (stock, prix) ----
    m = _re.search(r"(?:stock|prix|combien|où est|ou est)\s+(?:de|du|d'|coute|coûte)?\s*(.+)", ql)
    mots_action = ("ca ", "chiffre d'affaire", "benefice", "bénéfice", "vendu", "meilleur", "plus vendu", "moins vendu")
    if m and not any(w in ql for w in mots_action):
        nom_q = m.group(1).strip().rstrip("?")
        candidats = _chercher_produits(data, nom_q)
        if candidats:
            if len(candidats) == 1:
                cat, p = candidats[0]
                return jsonify({"ok":True, "type":"texte",
                    "reponse": f"« {p['nom']} » ({cat}) — Prix : {p['prix']:.2f} MAD, Stock actuel : {p['stock']}, Prix d'achat : {p.get('prix_achat',0):.2f} MAD."})
            else:
                liste = "\n".join(f"• {p['nom']} ({cat}) — {p['stock']} en stock, {p['prix']:.2f} MAD" for cat,p in candidats[:10])
                return jsonify({"ok":True, "type":"texte",
                    "reponse": f"{len(candidats)} produits trouvés :\n{liste}"})

    # ---- 4. PRODUIT LE PLUS / MOINS VENDU ----
    if "plus vendu" in ql or "meilleur produit" in ql or "best seller" in ql or "moins vendu" in ql:
        debut, fin, libelle = _periode_depuis_texte(ql)
        ventes = _ventes_periode(data, debut, fin)
        compte = {}
        for v in ventes:
            for art in v.get("articles", []):
                compte[art["nom"]] = compte.get(art["nom"], 0) + art["qte"]
        if not compte:
            return jsonify({"ok":True,"type":"texte","reponse":f"Aucune vente enregistrée sur {libelle}."})
        ordre = sorted(compte.items(), key=lambda x: -x[1])
        if "moins vendu" in ql:
            top = ordre[-5:][::-1]
            titre = f"Produits les moins vendus ({libelle})"
        else:
            top = ordre[:5]
            titre = f"Produits les plus vendus ({libelle})"
        liste = "\n".join(f"• {nom} — {qte:.0f} unité(s)" for nom,qte in top)
        return jsonify({"ok":True, "type":"texte", "reponse": f"{titre} :\n{liste}"})

    # ---- 5. GRAPHIQUE : évolution du CA ----
    if "graphique" in ql or "évolution" in ql or "evolution" in ql or "courbe" in ql:
        debut, fin, libelle = _periode_depuis_texte(ql)
        if not debut:
            fin_d = datetime.date.today()
            debut_d = fin_d - datetime.timedelta(days=29)
            debut, fin, libelle = debut_d.isoformat(), fin_d.isoformat(), "les 30 derniers jours"
        ventes = _ventes_periode(data, debut, fin)
        par_jour = {}
        for v in ventes:
            par_jour[v["date"]] = par_jour.get(v["date"], 0) + v["total"]
        jours_tries = sorted(par_jour.items())
        if not jours_tries:
            return jsonify({"ok":True,"type":"texte","reponse":f"Aucune vente sur {libelle}, impossible de générer le graphique."})
        return jsonify({"ok":True, "type":"graphique",
            "reponse": f"Voici l'évolution du chiffre d'affaires sur {libelle} :",
            "graphique": {
                "titre": f"Évolution du CA — {libelle}",
                "labels": [d for d,_ in jours_tries],
                "valeurs": [round(v,2) for _,v in jours_tries],
            }})

    # ---- 6. CA / BÉNÉFICE / NB VENTES sur une période ----
    if any(w in ql for w in ("ca ", "chiffre d'affaire", "chiffre daffaire", "recette", "benefice", "bénéfice", "combien j'ai vendu", "nombre de vente", "nb vente")):
        debut, fin, libelle = _periode_depuis_texte(ql)
        ventes = _ventes_periode(data, debut, fin)
        total = sum(v["total"] for v in ventes)
        benefice = 0
        for v in ventes:
            for art in v.get("articles", []):
                nom_base = art["nom"].split(" (")[0]
                _, _, p = trouver_produit(data, nom_base)
                pa = p.get("prix_achat", 0) if p else 0
                benefice += (art["prix"] - pa) * art["qte"]
        reponse = f"Sur {libelle} : {len(ventes)} vente(s), CA = {total:.2f} MAD, bénéfice net ≈ {benefice:.2f} MAD."
        return jsonify({"ok":True, "type":"texte", "reponse": reponse})

    # ---- Repli : rien reconnu ----
    return jsonify({"ok":True, "type":"texte",
        "reponse": "Je n'ai pas compris. Essayez par exemple : « CA d'aujourd'hui », « stock de Coca-Cola », « produits les plus vendus ce mois », « graphique du CA cette semaine », « ajoute 10 Coca au stock », « stock bas »."})

@app.route("/api/assistant/executer_action", methods=["POST"])
@gerant_requis
def api_assistant_executer_action():
    """Exécute une action proposée par l'assistant, UNIQUEMENT après
    confirmation explicite du gérant côté interface."""
    body = request.get_json()
    action = body.get("action", {})
    type_action = action.get("type")

    data = charger_donnees()

    if type_action == "set_stock":
        nom = action.get("nom","")
        valeur = action.get("valeur")
        cat, idx, p = trouver_produit(data, nom)
        if not p:
            return jsonify({"ok":False, "msg":"Produit introuvable"})
        try:
            p["stock"] = float(valeur)
        except (TypeError, ValueError):
            return jsonify({"ok":False, "msg":"Valeur invalide"})
        sauvegarder_donnees(data)
        return jsonify({"ok":True, "msg":f"Stock de « {nom} » mis à jour : {p['stock']}"})

    if type_action == "regler_solde_livreur":
        login = action.get("login","")
        soldes = data.setdefault("livreurs_soldes", {})
        montant = soldes.get(login, 0)
        soldes[login] = 0
        if montant > 0:
            data.setdefault("mouvements_caisse", []).append({
                "id":    str(uuid.uuid4())[:8],
                "date":  datetime.date.today().strftime("%Y-%m-%d"),
                "heure": datetime.datetime.now().strftime("%H:%M:%S"),
                "type":  "entree",
                "montant": montant,
                "motif": f"Remise camionnette — {action.get('nom',login)} (via Assistant)",
                "vendeur": session["user"]["nom"],
            })
        sauvegarder_donnees(data)
        return jsonify({"ok":True, "msg":f"Solde de {action.get('nom',login)} réglé ({montant:.2f} MAD)"})

    return jsonify({"ok":False, "msg":"Type d'action inconnu"})

# =============================================================================
#  CLIENTS FIDÈLES / CRÉDIT
# =============================================================================
@app.route("/api/clients")
@login_requis
def api_clients_liste():
    """Liste des clients fidèles (gérant et vendeur)."""
    data = charger_donnees()
    return jsonify(data.get("clients", []))

@app.route("/api/clients/ajouter", methods=["POST"])
@login_requis
def api_clients_ajouter():
    body = request.get_json()
    nom = body.get("nom","").strip()
    if not nom:
        return jsonify({"ok":False,"msg":"Le nom est obligatoire"})

    data = charger_donnees()
    data.setdefault("clients", [])
    nouveau = {
        "id":          str(uuid.uuid4())[:8],
        "nom":         nom,
        "telephone":   body.get("telephone","").strip(),
        "note":        body.get("note","").strip(),
        "solde_du":    0.0,
        "historique":  [],   # [{date, heure, type:"credit"|"paiement", montant, note}]
    }
    data["clients"].append(nouveau)
    sauvegarder_donnees(data)
    return jsonify({"ok":True,"client":nouveau})

@app.route("/api/clients/modifier", methods=["POST"])
@login_requis
def api_clients_modifier():
    body = request.get_json()
    cid  = body.get("id","")
    data = charger_donnees()
    for c in data.get("clients", []):
        if c["id"] == cid:
            c["nom"]       = body.get("nom", c["nom"]).strip()
            c["telephone"] = body.get("telephone", c.get("telephone","")).strip()
            c["note"]      = body.get("note", c.get("note","")).strip()
            sauvegarder_donnees(data)
            return jsonify({"ok":True})
    return jsonify({"ok":False,"msg":"Client introuvable"})

@app.route("/api/clients/supprimer", methods=["POST"])
@gerant_requis
def api_clients_supprimer():
    body = request.get_json()
    cid  = body.get("id","")
    data = charger_donnees()
    client = next((c for c in data.get("clients", []) if c["id"] == cid), None)
    if not client:
        return jsonify({"ok":False,"msg":"Client introuvable"})
    solde = client.get("solde_du", 0)
    if solde > 0:
        return jsonify({"ok":False,"msg":f"Impossible de supprimer : ce client a encore {solde:.2f} MAD de crédit dû."})
    if solde < 0:
        return jsonify({"ok":False,"msg":f"Impossible de supprimer : ce client a un avoir de {-solde:.2f} MAD en sa faveur."})
    data["clients"] = [c for c in data["clients"] if c["id"] != cid]
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

def _generer_ticket_paiement_credit(client, montant, nouveau_solde, cfg, w=42):
    """Génère le ticket de remboursement de crédit client."""
    sep  = "=" * w
    sep2 = "-" * w
    now  = datetime.datetime.now()

    lignes = [sep]
    if cfg.get("afficher_logo", True):
        nom = cfg.get("nom_commerce","FastFood POS")
        lignes.append(f"  {nom}".center(w))
        if cfg.get("slogan",""):     lignes.append(cfg["slogan"].center(w))
        if cfg.get("telephone",""): lignes.append(f"Tel : {cfg['telephone']}".center(w))
    lignes.append(sep)
    lignes.append("REÇU DE REMBOURSEMENT".center(w))
    lignes.append(sep2)
    lignes.append(f"{now.strftime('%Y-%m-%d')}  {now.strftime('%H:%M:%S')}".center(w))
    lignes.append(f"Client : {client['nom']}".ljust(w))
    if client.get("telephone"):
        lignes.append(f"Tel    : {client['telephone']}".ljust(w))
    lignes.append(sep2)
    lignes.append(f"{'Montant remboursé':<{w-12}} {montant:>8.2f} MAD")
    if nouveau_solde < 0:
        lignes.append(f"{'Avoir en sa faveur':<{w-12}} {-nouveau_solde:>8.2f} MAD")
        lignes.append("(déduit automatiquement au prochain".center(w))
        lignes.append("achat à crédit)".center(w))
    else:
        lignes.append(f"{'Nouveau solde dû':<{w-12}} {nouveau_solde:>8.2f} MAD")
    lignes.append(sep)
    if cfg.get("message_bas","").strip():
        lignes.append(cfg["message_bas"].center(w))
        lignes.append(sep)
    lignes.append("")
    return lignes


@app.route("/api/clients/paiement", methods=["POST"])
@login_requis
def api_clients_paiement():
    """Enregistre un remboursement partiel (ou total) du crédit d'un client."""
    body    = request.get_json()
    cid     = body.get("id","")
    montant = float(body.get("montant", 0))

    if montant <= 0:
        return jsonify({"ok":False,"msg":"Montant invalide"})

    data = charger_donnees()
    for c in data.get("clients", []):
        if c["id"] == cid:
            solde = c.get("solde_du", 0)
            c["solde_du"] = round(solde - montant, 2)
            c.setdefault("historique", []).append({
                "date":   datetime.date.today().strftime("%Y-%m-%d"),
                "heure":  datetime.datetime.now().strftime("%H:%M:%S"),
                "type":   "paiement",
                "montant": round(montant, 2),
                "vendeur": session["user"]["nom"],
                "note":   body.get("note",""),
            })

            # Mouvement de caisse : un remboursement client est une entrée
            # d'espèces (le client donne de l'argent au commerce).
            data.setdefault("mouvements_caisse", []).append({
                "date":    datetime.date.today().strftime("%Y-%m-%d"),
                "heure":   datetime.datetime.now().strftime("%H:%M:%S"),
                "type":    "remboursement_client",
                "montant": round(montant, 2),
                "vendeur": session["user"]["nom"],
                "client_id":  cid,
                "client_nom": c["nom"],
                "note":    f"Remboursement crédit — {c['nom']}",
            })

            sauvegarder_donnees(data)

            # Générer le ticket de remboursement
            cfg    = data["config_ticket"]
            w      = cfg.get("largeur_ticket", 42)
            lignes = _generer_ticket_paiement_credit(c, montant, c["solde_du"], cfg, w)
            ticket = "\n".join(lignes)

            # Imprimer directement sur l'imprimante caisse (type "client")
            imp = next((i for i in data.get("imprimantes",[]) if i.get("type")=="client" and i.get("actif") and i.get("imprimante_win")), None)
            if imp:
                ok_imp, msg_imp = _imprimer_windows(imp["imprimante_win"], lignes, titre=f"Remboursement {c['nom']}", cutter=imp.get('cutter',True), beep=imp.get('beep',False))
                return jsonify({"ok":True,"nouveau_solde":c["solde_du"],"ticket":ticket,
                                "impression":[{"imprimante":imp["nom"],"ok":ok_imp,"msg":msg_imp}],
                                "nb_imprimantes":1})

            return jsonify({"ok":True,"nouveau_solde":c["solde_du"],"ticket":ticket,"nb_imprimantes":0})
    return jsonify({"ok":False,"msg":"Client introuvable"})

# =============================================================================
#  IMPRIMANTES WINDOWS — Détection et impression
# =============================================================================
def _lister_imprimantes_windows():
    """Retourne la liste des imprimantes installées sur Windows."""
    try:
        import win32print
        try:
            printers = win32print.EnumPrinters(
                win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS,
                None, 2
            )
            noms = []
            for p in printers:
                try:
                    nom = p["pPrinterName"] if isinstance(p, dict) else str(p[2])
                    if nom: noms.append(nom)
                except Exception:
                    pass
        except Exception:
            # Fallback: énumération niveau 1
            printers = win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL, None, 1)
            noms = [p[2] for p in printers if p[2]]

        defaut = ""
        try: defaut = win32print.GetDefaultPrinter()
        except Exception: pass
        return {"printers": noms, "default": defaut, "ok": True}
    except ImportError:
        return {"printers":[], "default":"", "ok":False,
                "msg":"pywin32 non installé — pip install pywin32"}
    except Exception as e:
        return {"printers":[], "default":"", "ok":False, "msg":str(e)}

def _commande_qr_escpos(url, taille=6):
    """Construit la séquence de commandes ESC/POS standard (GS ( k) pour
    faire imprimer un QR code directement par l'imprimante thermique,
    sans passer par une image. Compatible avec la quasi-totalité des
    imprimantes tickets modernes (Epson, Star, et la plupart des modèles
    génériques chinois qui clonent le jeu de commandes Epson).
    taille va de 1 (très petit) à 16 (très grand) ; 6 est un bon défaut
    pour un ticket 80mm."""
    GS = b'\x1d'
    data_bytes = url.encode("utf-8")
    longueur = len(data_bytes) + 3
    pL = longueur & 0xFF
    pH = (longueur >> 8) & 0xFF

    sequence = b''
    sequence += GS + b'(k\x04\x00\x31\x41\x32\x00'        # Modèle QR (modèle 2)
    sequence += GS + b'(k\x03\x00\x31\x43' + bytes([taille])  # Taille des modules
    sequence += GS + b'(k\x03\x00\x31\x45\x31'              # Niveau de correction d'erreur M
    sequence += GS + b'(k' + bytes([pL, pH]) + b'\x31\x50\x30' + data_bytes  # Stocker les données
    sequence += GS + b'(k\x03\x00\x31\x51\x30'              # Imprimer le QR stocké
    return sequence

def _imprimer_windows(nom_imprimante, lignes_texte, titre="Ticket", cutter=True, beep=False, qr_url=None):
    """Imprime ESC/POS avec cutter auto et bip optionnel. Si qr_url est
    fourni, un QR code natif est imprimé juste avant la coupe du papier,
    centré, avec une légende au-dessus."""
    if not nom_imprimante:
        return False, "Nom imprimante vide"
    texte = "\n".join(lignes_texte) + "\n\n\n"
    try:
        tb = texte.encode("cp1252", errors="replace")
    except Exception:
        tb = texte.encode("ascii", errors="replace")

    ESC = b'\x1b'; GS = b'\x1d'
    data = ESC + b'@'  # Reset imprimante
    if beep:
        data += b'\x07'                                      # BEL universel (tous modèles)
        data += ESC + b'(A\x05\x00\x61\x03\x01\x02\x00'    # Bip Epson/Star 3x
    data += tb
    if qr_url:
        data += ESC + b'a\x01'   # Centrer
        data += "Scannez pour voir le menu complet\n".encode("cp1252", errors="replace")
        data += _commande_qr_escpos(qr_url)
        data += b'\n'
        data += ESC + b'a\x00'   # Retour alignement gauche
    if cutter:
        data += b'\n\n\n'           # Avance papier avant coupe
        data += GS + b'V\x41\x03'  # Coupe partielle (compatible plus de modèles)
        # Fallback coupe complète si partielle non supportée  
        # data += GS + b'V\x00'

    try:
        import win32print
        h = win32print.OpenPrinter(nom_imprimante)
        try:
            win32print.StartDocPrinter(h, 1, (titre, None, "RAW"))
            try:
                win32print.StartPagePrinter(h)
                win32print.WritePrinter(h, data)
                win32print.EndPagePrinter(h)
            finally:
                win32print.EndDocPrinter(h)
        finally:
            win32print.ClosePrinter(h)
        return True, "OK (RAW+ESC/POS)"
    except Exception as e1:
        pass

    try:
        import win32print, win32ui
        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(nom_imprimante)
        hdc.StartDoc(titre); hdc.StartPage()
        try:
            p = win32ui.CreateFont({"name":"Courier New","height":160,"weight":400})
            hdc.SelectObject(p)
        except Exception:
            pass
        x, y = 100, 100
        for l in lignes_texte:
            try: hdc.TextOut(x, y, str(l))
            except: pass
            y += 180
        hdc.EndPage(); hdc.EndDoc(); hdc.DeleteDC()
        return True, "OK (GDI)"
    except Exception as e2:
        return False, f"Erreur impression: {e2}"

@app.route("/api/imprimantes/windows")
@gerant_requis
def api_imprimantes_windows():
    """Retourne les imprimantes installées sur l'ordinateur Windows."""
    try:
        result = _lister_imprimantes_windows()
        return jsonify(result)
    except Exception as e:
        return jsonify({"printers":[],"default":"","ok":False,"msg":str(e)})

@app.route("/api/imprimantes")
@gerant_requis
def api_imprimantes_liste():
    data = charger_donnees()
    return jsonify(data.get("imprimantes", []))

@app.route("/api/imprimante/ajouter", methods=["POST"])
@gerant_requis
def api_imprimante_ajouter():
    body = request.get_json()
    data = charger_donnees()
    imp  = {
        "id":          str(uuid.uuid4())[:8],
        "nom":         body.get("nom", ""),
        "type":        body.get("type", "client"),   # client | cuisine
        "imprimante_win": body.get("imprimante_win", ""),  # Nom Windows exact
        "actif":       body.get("actif", True),
        "categories":  body.get("categories", []),
        "description": body.get("description", ""),
    }
    data.setdefault("imprimantes", []).append(imp)
    sauvegarder_donnees(data)
    return jsonify({"ok": True, "id": imp["id"]})

@app.route("/api/imprimante/modifier", methods=["POST"])
@gerant_requis
def api_imprimante_modifier():
    body   = request.get_json()
    data   = charger_donnees()
    imp_id = body.get("id", "")
    for i, imp in enumerate(data.get("imprimantes", [])):
        if imp["id"] == imp_id:
            data["imprimantes"][i].update({
                "nom":            body.get("nom",            imp["nom"]),
                "type":           body.get("type",           imp["type"]),
                "imprimante_win": body.get("imprimante_win", imp.get("imprimante_win","")),
                "actif":          body.get("actif",          imp["actif"]),
                "categories":     body.get("categories",     imp.get("categories",[])),
                "description":    body.get("description",    imp.get("description","")),
                "cutter":         body.get("cutter",         imp.get("cutter", True)),
                "beep":           body.get("beep",           imp.get("beep",   False)),
            })
            sauvegarder_donnees(data)
            return jsonify({"ok": True})
    return jsonify({"ok": False, "msg": "Imprimante introuvable"})

@app.route("/api/imprimante/supprimer", methods=["POST"])
@gerant_requis
def api_imprimante_supprimer():
    imp_id = request.get_json().get("id", "")
    data   = charger_donnees()
    data["imprimantes"] = [i for i in data.get("imprimantes", []) if i["id"] != imp_id]
    sauvegarder_donnees(data)
    return jsonify({"ok": True})

@app.route("/api/imprimante/tester", methods=["POST"])
@gerant_requis
def api_imprimante_tester():
    """Envoie une page de test sur l'imprimante Windows choisie."""
    body  = request.get_json()
    nom   = body.get("imprimante_win", "")
    if not nom:
        return jsonify({"ok": False, "msg": "Aucune imprimante sélectionnée"})
    cfg   = charger_donnees().get("config_ticket", {})
    lignes = [
        "=" * 40,
        "      TEST FASTFOOD POS",
        f"  Imprimante : {nom[:30]}",
        "=" * 40,
        f"  {cfg.get('nom_commerce','FastFood POS')}",
        f"  {cfg.get('adresse','')}",
        f"  {cfg.get('telephone','')}",
        "-" * 40,
        "  Article test          x1    10.00",
        "-" * 40,
        "  TOTAL :               10.00 MAD",
        "=" * 40,
        "  Imprimante OK !",
        "",
    ]
    ok, msg = _imprimer_windows(nom, lignes, titre="Test FastFood POS")
    if ok:
        return jsonify({"ok": True, "msg": f"Page de test envoyée sur «\u00a0{nom}\u00a0»"})
    return jsonify({"ok": False, "msg": msg})

@app.route("/api/imprimante/imprimer", methods=["POST"])
@login_requis
def api_imprimante_imprimer():
    """Imprime un ticket sur l'imprimante Windows configurée."""
    body      = request.get_json()
    imp_id    = body.get("imp_id", "")
    lignes    = body.get("lignes", [])
    titre     = body.get("titre", "Ticket")
    data      = charger_donnees()
    # Trouver l'imprimante
    imp = next((i for i in data.get("imprimantes",[]) if i["id"]==imp_id), None)
    if not imp:
        return jsonify({"ok": False, "msg": "Imprimante introuvable"})
    nom = imp.get("imprimante_win", "")
    if not nom:
        return jsonify({"ok": False, "msg": "Aucune imprimante Windows configurée"})
    ok, msg = _imprimer_windows(nom, lignes, titre=titre)
    return jsonify({"ok": ok, "msg": msg})


@app.route("/api/utilisateur/ajouter", methods=["POST"])
@gerant_requis
def api_utilisateur_ajouter():
    body  = request.get_json()
    data  = charger_donnees()
    login = body.get("login","").strip()
    if not login or login in data["utilisateurs"]:
        return jsonify({"ok":False,"msg":"Login vide ou déjà utilisé"})

    # Vérifier la limite d'utilisateurs de la licence
    lic     = charger_licence()
    max_u   = int(lic.get("max_utilisateurs", 0))
    nb_u    = len(data["utilisateurs"])
    if max_u > 0 and nb_u >= max_u:
        return jsonify({
            "ok":  False,
            "msg": f"🔒 Limite atteinte : votre abonnement « {lic.get('plan','Standard')} » "
                   f"autorise maximum {max_u} utilisateur(s). "
                   f"Contactez l'administrateur pour augmenter la limite."
        })

    data["utilisateurs"][login] = {
        "nom":  body.get("nom",""),
        "role": body.get("role","vendeur"),
        "mdp":  _hacher(body.get("mdp","")),
    }
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/utilisateur/supprimer", methods=["POST"])
@gerant_requis
def api_utilisateur_supprimer():
    login = request.get_json().get("login","")
    data  = charger_donnees()
    if login in data["utilisateurs"]:
        del data["utilisateurs"][login]
        sauvegarder_donnees(data)
        return jsonify({"ok":True})
    return jsonify({"ok":False})

@app.route("/api/utilisateur/modifier", methods=["POST"])
@gerant_requis
def api_utilisateur_modifier():
    body  = request.get_json()
    login = body.get("login","").strip()
    data  = charger_donnees()
    if login not in data["utilisateurs"]:
        return jsonify({"ok":False,"msg":"Utilisateur introuvable"})
    if body.get("nom"):
        data["utilisateurs"][login]["nom"]  = body["nom"]
    if body.get("role"):
        data["utilisateurs"][login]["role"] = body["role"]
    if body.get("mdp"):
        data["utilisateurs"][login]["mdp"]  = _hacher(body["mdp"])
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/ticket/config", methods=["POST"])
@gerant_requis
def api_ticket_config():
    body = request.get_json()
    data = charger_donnees()
    FORMATS = {"58mm":24,"80mm":42,"A5":56,"A4":72}
    fmt = body.get("format_ticket","80mm")
    data["config_ticket"].update({
        # Infos commerce
        "nom_commerce":     body.get("nom_commerce",""),
        "slogan":           body.get("slogan",""),
        "adresse":          body.get("adresse",""),
        "ville":            body.get("ville",""),
        "telephone":        body.get("telephone",""),
        "email":            body.get("email",""),
        "site_web":         body.get("site_web",""),
        "ice":              body.get("ice",""),
        "rc":               body.get("rc",""),
        # Ticket
        "message_haut":     body.get("message_haut",""),
        "message_bas":      body.get("message_bas",""),
        "format_ticket":    fmt,
        "largeur_ticket":   FORMATS.get(fmt,42),
        "afficher_logo":    body.get("afficher_logo",True),
        "afficher_date":    body.get("afficher_date",True),
        "afficher_serveur": body.get("afficher_serveur",True),
        "afficher_separateur": body.get("afficher_separateur",True),
        "afficher_notes_cuisine": body.get("afficher_notes_cuisine",True),
        "afficher_qr_menu": body.get("afficher_qr_menu",False),
        "afficher_tva":     body.get("afficher_tva",False),
        "taux_tva":         int(body.get("taux_tva",20)),
        # Facture
        "facture_titre":    body.get("facture_titre","FACTURE / REÇU"),
        "facture_conditions": body.get("facture_conditions",""),
        "facture_rib":      body.get("facture_rib",""),
        # Bon de cuisine
        "cuisine_titre":             body.get("cuisine_titre","BON DE CUISINE"),
        "cuisine_afficher_commerce": body.get("cuisine_afficher_commerce",False),
        "cuisine_afficher_table":    body.get("cuisine_afficher_table",True),
        "cuisine_afficher_id":       body.get("cuisine_afficher_id",False),
    })
    sauvegarder_donnees(data)
    return jsonify({"ok":True})

@app.route("/api/ticket/apercu", methods=["POST"])
@gerant_requis
def api_ticket_apercu():
    """Aperçu du ticket avec données fictives."""
    data = charger_donnees()
    cfg  = {**data["config_ticket"]}
    body = request.get_json()
    cfg.update(body)
    FORMATS = {"58mm":24,"80mm":42,"A5":56,"A4":72}
    cfg["largeur_ticket"] = FORMATS.get(cfg.get("format_ticket","80mm"), 42)
    vente_demo = {
        "date":"12/06/2026","heure":"14:30:00","vendeur":"Ahmed Rady","total":91.00,
        "articles":[
            {"nom":"Cappuccino Large","qte":2,"prix":20.00,"sous_total":40.00,"note":"Sans sucre"},
            {"nom":"Pizza Margherita 33cm","qte":1,"prix":55.00,"sous_total":55.00,"note":""},
            {"nom":"Jus d'Orange 50cl","qte":1,"prix":20.00,"sous_total":20.00,"note":"Bien frais"},
        ]
    }
    lignes = _generer_ticket_lignes(vente_demo, cfg, cfg["largeur_ticket"])

    # Aperçu du bon de cuisine
    vente_demo_cuisine = {**vente_demo, "id":"a1b2c3d4", "table_num":"5"}
    articles_demo = [
        {"nom":"Pizza Margherita 33cm","qte":1,"note":"Sans sucre"},
        {"nom":"Cappuccino Large","qte":2,"note":""},
    ]
    lignes_cuisine = _generer_bon_cuisine_lignes(vente_demo_cuisine, "CUISINE", articles_demo, cfg, cfg["largeur_ticket"])

    return jsonify({"ok":True,"apercu":"\n".join(lignes),"apercu_cuisine":"\n".join(lignes_cuisine)})

@app.route("/api/facture/generer", methods=["POST"])
@gerant_requis
def api_facture_generer():
    """Génère et imprime une facture pour une vente."""
    body     = request.get_json()
    vente_id = body.get("vente_id","")
    data     = charger_donnees()
    cfg      = data["config_ticket"]
    vente    = next((v for v in data["journal"] if v.get("id")==vente_id), None)
    if not vente:
        return jsonify({"ok":False,"msg":"Vente introuvable"})
    w      = max(cfg.get("largeur_ticket",42), 56)
    lignes = _generer_facture_lignes(vente, cfg, w)
    ticket = "\n".join(lignes)
    imp = next((i for i in data.get("imprimantes",[]) if i.get("type")=="client" and i.get("actif") and i.get("imprimante_win")), None)
    if imp:
        ok, msg = _imprimer_windows(imp["imprimante_win"], lignes, titre="Facture", cutter=imp.get('cutter',True), beep=imp.get('beep',False))
        return jsonify({"ok":ok,"msg":msg,"ticket":ticket})
    return jsonify({"ok":True,"ticket":ticket,"msg":"Aucune imprimante configurée"})

# =============================================================================
#  SAUVEGARDE AUTOMATIQUE QUOTIDIENNE
# =============================================================================
def _auto_backup_excel():
    """Lance la sauvegarde Excel automatique à minuit chaque jour."""
    while True:
        now  = datetime.datetime.now()
        # Calculer le temps jusqu'à la prochaine minuit
        next_midnight = (now + datetime.timedelta(days=1)).replace(
            hour=0, minute=1, second=0, microsecond=0)
        sleep_secs = (next_midnight - now).total_seconds()
        time.sleep(sleep_secs)

        # Générer le fichier Excel
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter

            hier = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            data = json.load(open(FICHIER_DONNEES, "r", encoding="utf-8")) if os.path.exists(FICHIER_DONNEES) else {}
            ventes = [v for v in data.get("journal",[]) if v.get("date","") == hier]

            if not ventes:
                continue  # Pas de ventes hier → pas de fichier

            wb  = openpyxl.Workbook()
            ws  = wb.active
            ws.title = f"Ventes {hier}"
            bleu  = PatternFill("solid", fgColor="1A237E")
            orange= PatternFill("solid", fgColor="FF8C00")
            blanc = Font(color="FFFFFF", bold=True)
            center= Alignment(horizontal="center")

            ws.merge_cells("A1:F1")
            ws["A1"] = f"Ventes du {hier}"
            ws["A1"].font=Font(bold=True,size=13,color="FFFFFF"); ws["A1"].fill=bleu; ws["A1"].alignment=center

            for col,h in enumerate(["Date","Heure","Vendeur","Nb Art.","Total MAD","Détail"],1):
                c=ws.cell(row=3,column=col,value=h); c.font=blanc; c.fill=orange; c.alignment=center

            total=0
            for r,v in enumerate(ventes,4):
                total+=v["total"]
                nb=sum(a["qte"] for a in v.get("articles",[]))
                det=" | ".join(f"{a['qte']}x {a['nom']}" for a in v.get("articles",[]))
                for col,val in enumerate([v["date"],v["heure"],v["vendeur"],nb,v["total"],det],1):
                    ws.cell(row=r,column=col,value=val)

            os.makedirs("sauvegardes", exist_ok=True)
            fichier = f"sauvegardes/ventes_{hier}.xlsx"
            wb.save(fichier)
            print(f"✅ Sauvegarde automatique : {fichier}")
        except Exception as e:
            print(f"⚠️ Erreur sauvegarde auto : {e}")

# Lancer le thread de sauvegarde automatique (export Excel ventes)
_backup_thread = threading.Thread(target=_auto_backup_excel, daemon=True)
_backup_thread.start()

def _auto_backup_donnees():
    """Sauvegarde complète de pos_data.json chaque jour à 3h du matin
    (heure creuse), pour pouvoir restaurer l'intégralité des données en
    cas de problème (pas seulement les ventes comme l'export Excel
    ci-dessus). Conserve les MAX_SAUVEGARDES_AUTO sauvegardes les plus
    récentes."""
    while True:
        now = datetime.datetime.now()
        prochaine = now.replace(hour=3, minute=0, second=0, microsecond=0)
        if prochaine <= now:
            prochaine += datetime.timedelta(days=1)
        time.sleep((prochaine - now).total_seconds())
        try:
            nom = creer_sauvegarde(raison="auto")
            if nom:
                print(f"✅ Sauvegarde automatique des données : {nom}")
        except Exception as e:
            print(f"⚠️ Erreur sauvegarde automatique des données : {e}")

_backup_donnees_thread = threading.Thread(target=_auto_backup_donnees, daemon=True)
_backup_donnees_thread.start()

# Sauvegarde immédiate au démarrage du serveur (filet de sécurité —
# capture l'état des données juste avant que de nouvelles ventes ne
# commencent, utile si l'arrêt précédent du serveur a été brutal).
creer_sauvegarde(raison="demarrage_serveur")

import atexit
def _sauvegarde_a_la_fermeture():
    """Crée une sauvegarde au moment où le serveur s'arrête proprement
    (Ctrl+C, fermeture de la fenêtre...). Ne couvre pas un arrêt brutal
    (coupure de courant), d'où la sauvegarde au démarrage ci-dessus en
    complément."""
    try:
        nom = creer_sauvegarde(raison="fermeture_serveur")
        if nom:
            print(f"✅ Sauvegarde de fermeture créée : {nom}")
    except Exception as e:
        print(f"⚠️ Erreur sauvegarde de fermeture : {e}")

atexit.register(_sauvegarde_a_la_fermeture)


import threading
_messages_cuisine = []   # Liste des messages en attente
_messages_lock    = threading.Lock()
_sse_clients      = []   # Clients SSE connectés (cuisine)

@app.route("/api/cuisine/envoyer", methods=["POST"])
@login_requis
def api_cuisine_envoyer():
    """Envoie un message/bon à la cuisine."""
    body = request.get_json()
    msg  = {
        "id":            str(uuid.uuid4())[:8],
        "heure":         datetime.datetime.now().strftime("%H:%M:%S"),
        "vendeur":       session["user"]["nom"],
        "login_vendeur": session["user"]["login"],  # Pour notifier uniquement ce vendeur
        "table":         body.get("table",""),
        "note":          body.get("note",""),
        "articles":      body.get("articles",[]),
        "statut":        "nouveau",
    }
    with _messages_lock:
        _messages_cuisine.append(msg)
        for q in _sse_clients:
            try: q.put(msg)
            except Exception: pass
    return jsonify({"ok":True,"msg":msg})

@app.route("/api/cuisine/messages")
def api_cuisine_messages():
    """Retourne tous les messages cuisine actifs."""
    with _messages_lock:
        actifs = [m for m in _messages_cuisine if m["statut"] != "pret"]
    return jsonify(actifs)

@app.route("/api/cuisine/pret_notifications")
@login_requis
def api_cuisine_pret_notifications():
    """Retourne les commandes 'prêt' pour le vendeur connecté uniquement."""
    login_actuel = session["user"]["login"]
    with _messages_lock:
        prets = [
            {
                "id":    m["id"],
                "heure": m.get("heure",""),
                "table": m.get("table",""),
                "items": [a["nom"]+(f" ×{a['qte']}" if a.get("qte",1)>1 else "") for a in m.get("articles",[])],
            }
            for m in _messages_cuisine
            if m.get("statut") == "pret"
            and m.get("login_vendeur", login_actuel) == login_actuel  # Filtrer par vendeur
        ]
    return jsonify({"ok":True, "notifications": prets})

@app.route("/api/cuisine/statut", methods=["POST"])
def api_cuisine_statut():
    """Met à jour le statut d'un message cuisine."""
    body   = request.get_json()
    msg_id = body.get("id","")
    statut = body.get("statut","en_cours")
    with _messages_lock:
        for m in _messages_cuisine:
            if m["id"] == msg_id:
                m["statut"] = statut
                break
    return jsonify({"ok":True})

@app.route("/api/cuisine/note", methods=["POST"])
def api_cuisine_note():
    """Met à jour la note globale d'un bon cuisine."""
    body   = request.get_json()
    msg_id = body.get("id","")
    note   = body.get("note","")
    with _messages_lock:
        for m in _messages_cuisine:
            if m["id"] == msg_id:
                m["note"] = note
                break
    return jsonify({"ok":True})

@app.route("/api/cuisine/note_article", methods=["POST"])
def api_cuisine_note_article():
    """Met à jour la note d'un article dans un bon cuisine."""
    body    = request.get_json()
    msg_id  = body.get("id","")
    art_idx = int(body.get("article_idx", 0))
    note    = body.get("note","")
    with _messages_lock:
        for m in _messages_cuisine:
            if m["id"] == msg_id:
                if 0 <= art_idx < len(m.get("articles",[])):
                    m["articles"][art_idx]["note"] = note
                break
    return jsonify({"ok":True})

@app.route("/api/cuisine/modifier_article", methods=["POST"])
def api_cuisine_modifier_article():
    """Modifie la quantité d'un article dans un bon cuisine, ou le retire si qte<=0."""
    body    = request.get_json()
    msg_id  = body.get("id","")
    art_idx = int(body.get("article_idx", 0))
    qte     = int(body.get("qte", 1))
    with _messages_lock:
        for m in _messages_cuisine:
            if m["id"] == msg_id:
                arts = m.get("articles",[])
                if 0 <= art_idx < len(arts):
                    if qte <= 0:
                        arts.pop(art_idx)
                    else:
                        arts[art_idx]["qte"] = qte
                break
    return jsonify({"ok":True})

@app.route("/api/cuisine/supprimer", methods=["POST"])
def api_cuisine_supprimer():
    """Supprime un message/bon cuisine."""
    msg_id = request.get_json().get("id","")
    with _messages_lock:
        _messages_cuisine[:] = [m for m in _messages_cuisine if m["id"] != msg_id]
    return jsonify({"ok":True})


@app.route("/cuisine")
def cuisine_page():
    """Page cuisine — accessible avec login cuisine ou sans login (accès direct)."""
    br = charger_branding()
    user = session.get("user", {"login":"cuisine","nom":"Cuisine","role":"cuisine"})
    return render_template("cuisine.html", br=br, user=user)

# =============================================================================
#  ROUTES — API SUPER ADMIN
# =============================================================================
@app.route("/api/licence/sauvegarder", methods=["POST"])
def api_licence_sauvegarder():
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False}), 403
    body = request.get_json()
    # Garder les champs existants et mettre à jour
    lic = charger_licence()
    lic.update({
        "client":           body.get("client", lic.get("client","")),
        "date_expiration":  body.get("date_expiration", lic.get("date_expiration","2099-12-31")),
        "note":             body.get("note", lic.get("note","")),
        "actif":            body.get("actif", lic.get("actif",True)),
        "max_utilisateurs": int(body.get("max_utilisateurs", lic.get("max_utilisateurs",0))),
        "plan":             body.get("plan", lic.get("plan","Illimité")),
    })
    with open(FICHIER_LICENCE,"w",encoding="utf-8") as f:
        json.dump(lic, f, ensure_ascii=False, indent=2)
    return jsonify({"ok":True})

@app.route("/api/branding/sauvegarder", methods=["POST"])
def api_branding_sauvegarder():
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False}), 403
    body = request.get_json()
    with open(FICHIER_BRANDING,"w",encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False, indent=2)
    return jsonify({"ok":True})

@app.route("/api/superadmin/reinitialiser", methods=["POST"])
def api_superadmin_reinitialiser():
    """Remet à zéro le journal des ventes, les mouvements de caisse et/ou
    les crédits clients. Réservé au Super Admin, avec re-saisie du code."""
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False,"msg":"Accès refusé"}), 403

    body = request.get_json()
    code = body.get("code","").strip()
    if _hacher(code) != SUPER_ADMIN_MDP:
        return jsonify({"ok":False,"msg":"Code Super Admin incorrect"})

    journal = bool(body.get("journal"))
    caisse  = bool(body.get("caisse"))
    credits = bool(body.get("credits"))
    if not (journal or caisse or credits):
        return jsonify({"ok":False,"msg":"Aucune option sélectionnée"})

    # Sécurité : toujours sauvegarder avant une remise à zéro, même partielle
    creer_sauvegarde(raison="avant_reinit_partielle")

    data = charger_donnees()
    elements = []
    if journal:
        data["journal"] = []
        elements.append("journal des ventes")
    if caisse:
        data["mouvements_caisse"] = []
        elements.append("mouvements de caisse")
    if credits:
        for c in data.get("clients", []):
            c["solde_du"]   = 0.0
            c["historique"] = []
        elements.append("crédits clients")
    sauvegarder_donnees(data)

    return jsonify({"ok":True,"msg":f"Réinitialisé : {', '.join(elements)}."})

@app.route("/api/superadmin/reinitialiser_totale", methods=["POST"])
def api_superadmin_reinitialiser_totale():
    """Remise à zéro TOTALE de l'application — efface absolument toutes
    les données (catalogue, ventes, clients, fournisseurs, stock,
    utilisateurs sauf Super Admin...) pour préparer la revente de
    l'application à un nouveau client. Action irréversible (mais une
    sauvegarde de sécurité est créée automatiquement avant)."""
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False,"msg":"Accès refusé"}), 403

    body = request.get_json()
    code = body.get("code","").strip()
    if _hacher(code) != SUPER_ADMIN_MDP:
        return jsonify({"ok":False,"msg":"Code Super Admin incorrect"})

    confirmation = body.get("confirmation","").strip()
    if confirmation != "SUPPRIMER TOUT":
        return jsonify({"ok":False,"msg":"Veuillez taper exactement « SUPPRIMER TOUT » pour confirmer."})

    # Sécurité : sauvegarde complète avant l'effacement total
    nom_sauvegarde = creer_sauvegarde(raison="avant_remise_a_zero_totale")

    data_vide = {
        "catalogue": {}, "utilisateurs": {
            "gerant":  {"role":"gerant",  "mdp":_hacher("1234"), "nom":"Gérant"},
            "vendeur": {"role":"vendeur", "mdp":_hacher("0000"), "nom":"Vendeur"},
        },
        "journal": [], "achats": [], "fournisseurs": [], "clients": [],
        "mouvements_caisse": [], "cheques_fournisseurs": [], "ingredients": [],
        "imprimantes": [], "tables": {},
        "livreurs_stock": {}, "livreurs_soldes": {}, "livreurs_positions": {},
        "livreurs_tournee": {}, "bons_commande": [],
        "config_ticket": {
            "nom_commerce": "Mon Commerce", "slogan": "", "adresse": "", "ville": "",
            "telephone": "", "email": "", "site_web": "", "ice": "", "rc": "",
            "message_haut": "", "message_bas": "Merci pour votre visite !",
            "format_ticket": "80mm", "largeur_ticket": 42, "afficher_logo": True,
            "afficher_date": True, "afficher_serveur": True, "afficher_separateur": True,
            "afficher_notes_cuisine": True, "cuisine_titre": "BON DE CUISINE",
            "cuisine_afficher_commerce": False, "cuisine_afficher_table": True,
            "cuisine_afficher_id": False, "facture_titre": "FACTURE / REÇU",
            "facture_conditions": "Paiement à réception.", "facture_rib": "",
            "afficher_logo_facture": True, "afficher_tva": False, "taux_tva": 20,
        },
    }
    sauvegarder_donnees(data_vide)

    # Réinitialiser aussi le branding à des valeurs neutres
    branding_vide = {"nom_app": "FastFood POS", "slogan": "Système de Caisse",
                      "emoji": "🛒", "couleur_en_tete": "#1A237E"}
    with open(FICHIER_BRANDING, "w", encoding="utf-8") as f:
        json.dump(branding_vide, f, ensure_ascii=False, indent=2)

    return jsonify({"ok":True,
        "msg":"Toutes les données ont été effacées. L'application est prête à être livrée à un nouveau client. "
              f"Une sauvegarde de l'ancien état a été conservée ({nom_sauvegarde}) au cas où."})

@app.route("/api/superadmin/sauvegardes/liste", methods=["GET"])
def api_superadmin_sauvegardes_liste():
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False,"msg":"Accès refusé"}), 403
    return jsonify({"ok":True, "sauvegardes": lister_sauvegardes()})

@app.route("/api/superadmin/sauvegardes/creer", methods=["POST"])
def api_superadmin_sauvegardes_creer():
    """Sauvegarde manuelle à la demande, déclenchée par le Super Admin."""
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False,"msg":"Accès refusé"}), 403
    nom = creer_sauvegarde(raison="manuelle")
    if nom:
        return jsonify({"ok":True, "msg":f"Sauvegarde créée : {nom}", "nom": nom})
    return jsonify({"ok":False, "msg":"Aucune donnée à sauvegarder pour le moment."})

@app.route("/api/superadmin/sauvegardes/restaurer", methods=["POST"])
def api_superadmin_sauvegardes_restaurer():
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False,"msg":"Accès refusé"}), 403
    body = request.get_json()
    code = body.get("code","").strip()
    if _hacher(code) != SUPER_ADMIN_MDP:
        return jsonify({"ok":False,"msg":"Code Super Admin incorrect"})
    nom_fichier = body.get("nom","").strip()
    if not nom_fichier:
        return jsonify({"ok":False,"msg":"Aucune sauvegarde sélectionnée"})
    ok, msg = restaurer_sauvegarde(nom_fichier)
    return jsonify({"ok":ok, "msg":msg})

@app.route("/api/superadmin/gerant/mot_de_passe_temporaire", methods=["POST"])
def api_superadmin_gerant_mdp_temporaire():
    """Génère un nouveau mot de passe temporaire à 4 chiffres pour le
    compte gérant, et force son changement à la prochaine connexion."""
    if session.get("user",{}).get("login") != SUPER_ADMIN_LOGIN:
        return jsonify({"ok":False,"msg":"Accès refusé"}), 403
    body = request.get_json()
    code = body.get("code","").strip()
    if _hacher(code) != SUPER_ADMIN_MDP:
        return jsonify({"ok":False,"msg":"Code Super Admin incorrect"})

    login_gerant = body.get("login", "gerant").strip()
    data = charger_donnees()
    if login_gerant not in data.get("utilisateurs", {}):
        return jsonify({"ok":False,"msg":f"Utilisateur « {login_gerant} » introuvable."})
    if data["utilisateurs"][login_gerant].get("role") != "gerant":
        return jsonify({"ok":False,"msg":"Ce compte n'a pas le rôle gérant."})

    nouveau_mdp = f"{secrets.randbelow(10000):04d}"
    data["utilisateurs"][login_gerant]["mdp"] = _hacher(nouveau_mdp)
    data["utilisateurs"][login_gerant]["mdp_a_changer"] = True
    sauvegarder_donnees(data)

    return jsonify({"ok":True,
        "msg": f"Nouveau mot de passe temporaire pour « {login_gerant} » : {nouveau_mdp}. "
               "Communiquez-le au gérant — il devra le changer à sa prochaine connexion.",
        "mdp_temporaire": nouveau_mdp})

# =============================================================================
#  ROUTE IMAGE PRODUITS + PWA
# =============================================================================
@app.route("/static/images_produits/<path:filename>")
def image_produit(filename):
    return send_from_directory(DOSSIER_IMAGES, filename)

@app.route("/static/sw.js")
def service_worker():
    """Service Worker pour PWA — servi depuis /static/sw.js."""
    return send_from_directory("static", "sw.js",
                               mimetype="application/javascript")

@app.route("/installer")
def installer_page():
    """Page d'aide à l'installation de la PWA sur téléphone."""
    br = charger_branding()
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        ip = "127.0.0.1"
    return render_template("installer_guide.html", br=br, ip=ip)

# =============================================================================
#  DÉMARRAGE
# =============================================================================


if __name__ == "__main__":
    print("\n" + "="*55)
    print("  🍕  FastFood POS — Serveur Web")
    print("="*55)
    print(f"  💻  PC local     : http://localhost:5000")
    print(f"  📱  Téléphones   : http://{_IP_LOCALE}:5000")
    print(f"  🔑  Gérant       : gerant / 1234")
    print(f"  👤  Vendeur      : vendeur / 0000")
    print(f"  🔐  Super Admin  : superadmin / 9999 (accès secret)")
    print("="*55)
    print("  Ctrl+C pour arrêter\n")
    app.run(host="0.0.0.0", port=5000, debug=False)
