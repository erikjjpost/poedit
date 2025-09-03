
import pandas as pd
import requests
import time
import datetime

# Config
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3"
CSV_IN = "GDPR.csv"
CSV_OUT = "GDPR_translated.csv"
TEXT_COL = 5  # Engelse tekst in kolomindex 5
TRANSLATED_COL = "translation_nl"
DELAY_BETWEEN_REQUESTS = 1.0  # om overbelasting te voorkomen

def vertaal_tekst_zakelijk(msgid):
    prompt = f"""
Je bent een juridisch vertaler gespecialiseerd in Europese regelgeving.
Vertaal onderstaande tekst van de GDPR (AVG) naar zakelijk en juridisch correct Nederlands.
Begrippen zoals 'personal data', 'controller', en 'data subject' moeten worden vertaald volgens de officiële Nederlandse AVG-terminologie.
Vertaal zo nauwkeurig mogelijk zonder uitleg of toevoegingen.
Vertaal uitsluitend de tekst, zonder aanhalingstekens of extra zinnen.

"{msgid}"
"""
    try:
        r = requests.post(
            OLLAMA_URL,
            json={"model": MODEL, "prompt": prompt, "stream": False},
            timeout=30
        )
        if r.status_code == 200:
            return r.json()["response"].strip().strip('"')
        else:
            return f"[Error {r.status_code}]"
    except Exception as e:
        return f"[Exception: {e}]"

def main():
    df = pd.read_csv(CSV_IN)

    if TRANSLATED_COL not in df.columns:
        df[TRANSLATED_COL] = ""

    for idx, row in df.iterrows():
        tekst = str(row.iloc[TEXT_COL]).strip()
        bestaande = str(row.get(TRANSLATED_COL, "")).strip()

        if tekst and not bestaande and not tekst.lower().startswith("na"):
            print(f"🔄 [{idx}] Vertaal: {tekst[:50]}...")
            vertaling = vertaal_tekst_zakelijk(tekst)
            df.at[idx, TRANSLATED_COL] = vertaling
            print(f"✅ [{idx}] → {vertaling[:50]}")
            time.sleep(DELAY_BETWEEN_REQUESTS)

        if idx % 10 == 0:
            backup_name = f"GDPR_auto_{datetime.datetime.now().strftime('%H%M%S')}.csv"
            df.to_csv(backup_name, index=False)

    df.to_csv(CSV_OUT, index=False)
    print(f"✅ Alle vertalingen opgeslagen in {CSV_OUT}")

if __name__ == "__main__":
    main()
