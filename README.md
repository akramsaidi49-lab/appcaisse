# FastFood POS — Application Web

## Installation

```bash
pip install flask
```

## Démarrage

```bash
python app.py
```

## Accès

- **PC local** : http://localhost:5000
- **Téléphone/tablette** (même WiFi) : http://IP_DU_PC:5000

L'IP s'affiche automatiquement au démarrage du serveur.

## Comptes

| Rôle | Login | PIN |
|---|---|---|
| Gérant | gerant | 1234 |
| Vendeur | vendeur | 0000 |
| Super Admin | superadmin | admin2024 |

## Structure

```
fastfood_web/
├── app.py                  ← Serveur Flask (lancer ce fichier)
├── requirements.txt
├── pos_data.json           ← Données (créé automatiquement)
├── pos_licence.json        ← Licence (créé automatiquement)
├── pos_branding.json       ← Personnalisation (créé automatiquement)
├── static/
│   └── images_produits/    ← Photos des produits
└── templates/
    ├── login.html
    ├── caisse.html
    ├── gerant.html
    └── superadmin.html
```

© Développé par AKRAM SAIDI | 0671041101
