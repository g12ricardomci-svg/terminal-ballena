"""E5 · Examen 2023-01-01 -> 2026-11 (UNA sola vez). Protección:
 1) solo se abre si alguna variante pasó E1-E4 de forma FORMAL (res/e3e4_validar.json: formal y PASA y E4 pasa);
 2) candado res/EXAMEN_ABIERTO.lock: si existe, se niega a correr (no hay segunda apertura);
 3) el resto del código no puede cargar minutos >= 2023-01-01 (assert en correr.py; corte en base.cargar)."""
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import RES

LOCK = f"{RES}/EXAMEN_ABIERTO.lock"
if os.path.exists(LOCK):
    sys.exit("EXAMEN YA ABIERTO UNA VEZ (" + open(LOCK).read().strip() + "): segunda apertura prohibida.")
j = json.load(open(f"{RES}/e3e4_validar.json"))
pasan = [v for v, w in j.items() if w.get("formal") and isinstance(w.get("criterios"), dict) and w["criterios"].get("PASA")
         and all(x.get("pasa") for x in w.get("E4", {}).get("libro10", {}).values())]
ahora = datetime.datetime.now(datetime.timezone.utc).isoformat()
if not pasan:
    msg = f"{ahora} · Ninguna variante pasó E1-E4: el EXAMEN NO SE ABRE (se guarda 2023-2026 para otra pregunta)."
    open(f"{RES}/examen_no_abierto.txt", "w").write(msg + "\n")
    print(msg)
    sys.exit(0)
open(LOCK, "w").write(ahora + " " + ",".join(pasan))
raise SystemExit("Llegó algo al examen: implementar la corrida congelada aquí (no ha ocurrido).")
