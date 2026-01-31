import requests
import time
import threading

# ------------------------------
# CONFIGURATION
# ------------------------------
TOKEN = "8142748484:AAHLYH64ain0vact0iYZmD-gm8XeZl3mt2o"  # Ton token Telegram
CHAT_ID = 1088434888                                       # Ton chat_id
API_KEY = "8d053f90-eb17-479f-96f2-b11792431e3d"         # Ton API OddsPapi

SEUIL_CHUTE = 0.09    # 9% de chute
INTERVALLE = 900      # 15 minutes pour plan gratuit
BOOKMAKER = "1xbet"   # Bookmaker surveillé
SPORT_ID = 10         # Football

# ⚠️ Plan gratuit : 2-3 ligues maximum
TOURNAMENT_IDS = [17, 8]  # Exemple : Premier League + LaLiga

# Stockage des dernières cotes
derniere_cote = {}

# ------------------------------
# FONCTION ENVOI TELEGRAM
# ------------------------------
def envoyer_alerte(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = {"chat_id": CHAT_ID, "text": message}
    try:
        requests.post(url, data=data)
        print("Alerte envoyée ✅")
    except Exception as e:
        print("Erreur Telegram :", e)

# ------------------------------
# RÉCUPÉRATION DES COTES
# ------------------------------
def recuperer_cotes(tournament_ids):
    if not tournament_ids:
        return []
    ids_str = ",".join([str(tid) for tid in tournament_ids])
    url = f"https://api.oddspapi.io/v4/odds-by-tournaments?bookmaker={BOOKMAKER}&tournamentIds={ids_str}&apiKey={API_KEY}"
    try:
        r = requests.get(url)
        if r.status_code != 200:
            print(f"Erreur OddsPapi ({BOOKMAKER}) :", r.status_code)
            return []
        return r.json().get('odds', [])
    except Exception as e:
        print(f"Erreur récupération cotes ({BOOKMAKER}) :", e)
        return []

# ------------------------------
# VÉRIFICATION DES CHUTES
# ------------------------------
def verifier_chutes():
    cotes = recuperer_cotes(TOURNAMENT_IDS)
    if not cotes:
        print("Aucune cote récupérée. Nouvelle vérification dans", INTERVALLE, "s")
        return

    for match in cotes:
        try:
            match_id = match['fixtureId']
            home = match['homeTeam']
            away = match['awayTeam']
            messages_match = []

            # 1X2
            odds_1x2 = match.get('odds', {}).get('1X2', {})
            for key in ['home','draw','away']:
                if key not in odds_1x2:
                    continue
                cote = odds_1x2[key]

                if match_id not in derniere_cote:
                    derniere_cote[match_id] = {}
                if key not in derniere_cote[match_id]:
                    derniere_cote[match_id][key] = cote
                    continue

                variation = (derniere_cote[match_id][key] - cote)/derniere_cote[match_id][key]
                if variation >= SEUIL_CHUTE:
                    messages_match.append({
                        "type": "1X2",
                        "market": key.capitalize(),
                        "old": derniere_cote[match_id][key],
                        "new": cote,
                        "pct": variation*100
                    })
                derniere_cote[match_id][key] = cote

            # Totals
            totals = match.get('odds', {}).get('totals', [])
            for total in totals:
                line = total.get('line')
                for key in ['over','under']:
                    if key not in total:
                        continue
                    cote_total = total[key]
                    total_key = f"total_{line}_{key}"

                    if match_id not in derniere_cote:
                        derniere_cote[match_id] = {}
                    if total_key not in derniere_cote[match_id]:
                        derniere_cote[match_id][total_key] = cote_total
                        continue

                    variation_total = (derniere_cote[match_id][total_key] - cote_total)/derniere_cote[match_id][total_key]
                    if variation_total >= SEUIL_CHUTE:
                        messages_match.append({
                            "type": "Total",
                            "market": f"{key.capitalize()} {line}",
                            "old": derniere_cote[match_id][total_key],
                            "new": cote_total,
                            "pct": variation_total*100
                        })
                    derniere_cote[match_id][total_key] = cote_total

            # Envoyer alertes classées
            if messages_match:
                messages_match.sort(key=lambda x: x['pct'], reverse=True)
                texte = f"⚠️ Chutes détectées pour {home} vs {away} ({BOOKMAKER}) :\n"
                for m in messages_match:
                    texte += f"{m['type']} {m['market']}: {m['old']} → {m['new']} ({m['pct']:.1f}%)\n"
                envoyer_alerte(texte)

        except Exception as e:
            print("Erreur match :", e)

# ------------------------------
# BOUCLE PRINCIPALE
# ------------------------------
def bot_oddsapi():
    while True:
        verifier_chutes()
        print(f"Nouvelle vérification dans {INTERVALLE} secondes...\n")
        time.sleep(INTERVALLE)

# ------------------------------
# THREAD EN ARRIÈRE-PLAN
# ------------------------------
thread = threading.Thread(target=bot_oddsapi)
thread.daemon = True
thread.start()

print("✅ Bot OddsPapi Multi-Ligues prêt pour Render ! Telegram sera alerté automatiquement !")

# ------------------------------
# GARDER LE SCRIPT ACTIF
# ------------------------------
while True:
    time.sleep(600)
