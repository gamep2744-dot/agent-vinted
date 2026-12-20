import json, math, os, sys, time
import requests

BASE = "https://www.vinted.fr"
cfg = json.load(open("config.json", encoding="utf-8"))
CASH = cfg["cash"]
SHIP = cfg["shipping"]
PACK = cfg["packaging"]
RESERVE = 2.0
PROT_F, PROT_P = 0.70, 0.05


def mult(c):
    return 3 if c < 50 else 2.5 if c < 200 else 2


def telegram(text):
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        print("[telegram non configuré]", text)
        return
    requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                  json={"chat_id": chat, "text": text, "disable_web_page_preview": True}, timeout=20)


def price_of(item):
    p = item.get("price")
    if isinstance(p, dict):
        p = p.get("amount")
    try:
        return float(p)
    except (TypeError, ValueError):
        return None


def resale_guess(title):
    t = title.lower()
    for key, val in cfg["prices"].items():
        if all(w in t for w in key.lower().split()):
            return val
    return None


def main():
    try:
        seen = set(json.load(open("seen.json")))
    except Exception:
        seen = set()

    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                      "Accept": "application/json, text/plain, */*", "Accept-Language": "fr-FR,fr;q=0.9"})
    s.get(BASE, timeout=20)

    cap = CASH - RESERVE
    m = mult(CASH)
    found = 0

    for srch in cfg["searches"]:
        r = s.get(f"{BASE}/api/v2/catalog/items", timeout=20, params={
            "search_text": srch["q"], "price_to": srch["max"],
            "order": "newest_first", "per_page": 30})
        if r.status_code != 200:
            print("Vinted a répondu", r.status_code, "- probablement bloqué.")
            sys.exit(1)
        for it in r.json().get("items", []):
            iid = it.get("id")
            if iid in seen:
                continue
            seen.add(iid)
            p = price_of(it)
            title = it.get("title", "")
            resale = resale_guess(title)
            if p is None or resale is None:
                continue
            total = p + PROT_F + PROT_P * p + SHIP
            net = resale - total - PACK
            if total > cap or resale < m * total or net <= 0:
                continue
            max_total = min(resale / m, cap)
            max_p = (max_total - PROT_F - SHIP) / (1 + PROT_P)
            offer = math.floor(min(p * 0.75, max_p) * 10) / 10
            found += 1
            telegram(f"🎮 BONNE AFFAIRE\n{title}\nPrix : {p:.2f} € · coût total : {total:.2f} €\n"
                     f"Revente estimée : {resale:.2f} € · marge nette : {net:.2f} €\n"
                     f"Offre conseillée : {offer:.2f} € (max {max_p:.2f} €)\n"
                     f"\nMessage à copier :\nBonjour, votre annonce m’intéresse ! Je peux vous proposer "
                     f"{offer:.2f} € ? Merci d’avance.\n\n"
                     f"{it.get('url') or BASE + '/items/' + str(iid)}")
        time.sleep(3)

    json.dump(list(seen)[-3000:], open("seen.json", "w"))
    print("Terminé,", found, "alerte(s).")


main()
