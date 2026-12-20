#!/usr/bin/env python3
"""Muse Studio Lane 7 dataset generator. All data SYNTHETIC and labeled as such.
No real persons, no real GSTINs (PAN segment uses reserved ZZZZZ pattern), no scraped data.
Seeded RNG for reproducibility."""
import csv, json, random, hashlib, datetime, os

OUT = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(20261220)

# ---------- GSTIN checksum (standard mod-36 algorithm) ----------
CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
def gstin_checksum(first14: str) -> str:
    factor, total = 2, 0
    for ch in reversed(first14):
        add = factor * CHARS.index(ch)
        factor = 1 if factor == 2 else 2
        add = (add // 36) + (add % 36)
        total += add
    return CHARS[(36 - (total % 36)) % 36]

def synthetic_gstin(state: str) -> str:
    # Reserved synthetic PAN segment: ZZZZZ + 4 digits + Z (cannot be a real PAN holder pattern in practice; flagged synthetic in datasheet)
    pan = "ZZZZZ" + f"{rng.randint(0,9999):04d}" + "Z"
    first14 = state + pan + str(rng.randint(1,9)) + "Z"
    return first14 + gstin_checksum(first14)

STATES = ["27","29","07","24","33","19","09","06","36","32","23","08","03","10","21"]
HSN = [("998314","IT services",18),("998313","Consulting services",18),("847130","Laptops",18),
("851712","Smartphones",18),("610910","Cotton t-shirts",5),("090121","Coffee",5),
("300490","Medicaments",12),("870380","Electric vehicles",5),("940360","Furniture",18),
("998222","Accounting services",18),("996331","Restaurant services",5),("854442","Cables",18),
("100630","Rice",0),("271012","Petrol",28),("330499","Cosmetics",18),("490110","Books",0)]

# ---------- D1: GST invoices ----------
rows = []
start = datetime.date(2025,1,1)
for i in range(10000):
    s_state, b_state = rng.choice(STATES), rng.choice(STATES)
    hsn, cat, rate = rng.choice(HSN)
    qty = rng.randint(1,500)
    unit = round(rng.uniform(50, 50000), 2)
    taxable = round(qty*unit, 2)
    intra = (s_state == b_state)
    tax = round(taxable*rate/100, 2)
    cgst = sgst = round(tax/2,2) if intra else 0.0
    igst = 0.0 if intra else tax
    total = round(taxable+tax, 2)
    anomaly = "none"; arith_ok = True
    r = rng.random()
    if r < 0.04:
        anomaly = "tax_split_wrong"; cgst, sgst, igst = (0.0,0.0,tax) if intra else (round(tax/2,2), round(tax/2,2), 0.0); arith_ok=False
    elif r < 0.07:
        anomaly = "total_mismatch"; total = round(total + rng.choice([-1,1])*round(rng.uniform(1,500),2),2); arith_ok=False
    elif r < 0.09:
        anomaly = "rate_mismatch"; tax = round(taxable*rng.choice([5,12,18,28])/100,2); total=round(taxable+tax,2); arith_ok=False
    sg = synthetic_gstin(s_state); bg = synthetic_gstin(b_state)
    if r >= 0.09 and r < 0.11:
        anomaly = "bad_checksum"; sg = sg[:14] + ("A" if sg[14]!="A" else "B"); arith_ok=False
    rows.append({
        "invoice_id": f"SYN-INV-{i+1:06d}",
        "issue_date": (start+datetime.timedelta(days=rng.randint(0,700))).isoformat(),
        "seller_state_code": s_state, "buyer_state_code": b_state,
        "seller_gstin_synthetic": sg, "buyer_gstin_synthetic": bg,
        "hsn_code": hsn, "category": cat, "quantity": qty, "unit_price_inr": unit,
        "taxable_value_inr": taxable, "gst_rate_pct": rate,
        "cgst_inr": cgst, "sgst_inr": sgst, "igst_inr": igst, "total_inr": total,
        "place_of_supply_state": b_state, "intra_state": intra,
        "reverse_charge": rng.random()<0.05, "payment_terms_days": rng.choice([0,7,15,30,45,60]),
        "arithmetic_consistent": arith_ok, "anomaly_type": anomaly,
        "is_synthetic": True,
    })
with open(f"{OUT}/india-gst-invoice-synthetic-v1.csv","w",newline="") as f:
    w=csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
with open(f"{OUT}/india-gst-invoice-synthetic-v1-sample100.csv","w",newline="") as f:
    w=csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows[:100])
print("D1", len(rows), "anomalies:", sum(1 for r in rows if r["anomaly_type"]!="none"))

# ---------- D2: EN-HI MTPE corpus (template-generated, synthetic) ----------
DOMAINS = {
 "gst": [("The invoice total includes {rate} percent GST.", "चालान की कुल राशि में {rate} प्रतिशत GST शामिल है।", "Invoice ki kul rashi me {rate} percent GST shamil hai."),
         ("Please verify the GSTIN before claiming input tax credit.", "इनपुट टैक्स क्रेडिट का दावा करने से पहले GSTIN की जांच करें।", "Input tax credit claim karne se pehle GSTIN verify karein."),
         ("The return for {month} must be filed by the {day}th.", "{month} की रिटर्न {day} तारीख तक दाखिल करनी होगी।", "{month} ki return {day} tak file karni hogi.")],
 "banking": [("Your account balance is {amt} rupees.", "आपके खाते का बैलेंस {amt} रुपये है।", "Aapke account ka balance {amt} rupaye hai."),
         ("The OTP is valid for {mins} minutes.", "OTP {mins} मिनट के लिए मान्य है।", "OTP {mins} minute ke liye valid hai."),
         ("Interest will be credited on {date}.", "ब्याज {date} को जमा किया जाएगा।", "Byaaj {date} ko credit hoga.")],
 "ecommerce": [("Your order of {item} will arrive in {days} days.", "आपका {item} का ऑर्डर {days} दिनों में आएगा।", "Aapka {item} ka order {days} din me aayega."),
         ("Cash on delivery is available for this item.", "इस वस्तु के लिए कैश ऑन डिलीवरी उपलब्ध है।", "Is item ke liye cash on delivery available hai."),
         ("The refund of {amt} rupees has been processed.", "{amt} रुपये का रिफंड प्रोसेस हो गया है।", "{amt} rupaye ka refund process ho gaya hai.")],
 "exam": [("The exam will be held on {date} at {time}.", "परीक्षा {date} को {time} बजे होगी।", "Exam {date} ko {time} baje hoga."),
         ("Each question carries {marks} marks.", "प्रत्येक प्रश्न के {marks} अंक हैं।", "Har question ke {marks} marks hain."),
         ("Candidates must carry their admit card.", "उम्मीदवारों को अपना एडमिट कार्ड लाना होगा।", "Candidates ko apna admit card lana hoga.")],
 "health": [("Take one tablet {freq} after meals.", "भोजन के बाद {freq} एक गोली लें।", "Khane ke baad {freq} ek goli lein."),
         ("Your appointment is confirmed for {date}.", "आपकी अपॉइंटमेंट {date} के लिए तय है।", "Aapki appointment {date} ke liye confirm hai."),
         ("Drink at least {litres} litres of water daily.", "रोज़ कम से कम {litres} लीटर पानी पिएं।", "Roz kam se kam {litres} litre paani piyein.")],
}
MONTHS=["January","February","March","April","May","June","July","August","September","October","November","December"]
ITEMS=["shoes","a phone case","headphones","a kurta","a notebook","a water bottle"]
rows2=[]
for i in range(3000):
    dom = rng.choice(list(DOMAINS.keys()))
    en_t, hi_t, hg_t = rng.choice(DOMAINS[dom])
    vals = {"rate": rng.choice([5,12,18,28]), "month": rng.choice(MONTHS), "day": rng.choice([11,20,25]),
            "amt": rng.choice([499,999,1500,2500,10000]), "mins": rng.choice([5,10,15]),
            "date": f"{rng.randint(1,28)} {rng.choice(MONTHS)} 2026", "item": rng.choice(ITEMS),
            "days": rng.randint(2,7), "time": rng.choice(["9 AM","2 PM","10 AM"]), "marks": rng.choice([1,2,4]),
            "freq": rng.choice(["twice daily","once daily","three times daily"]), "litres": rng.choice([2,3])}
    try:
        en, hi, hg = en_t.format(**vals), hi_t.format(**vals), hg_t.format(**vals)
    except KeyError:
        continue
    err = rng.choice(["none","none","none","terminology","word_order","register","number_format"])
    rows2.append({"id": f"SYN-MTPE-{len(rows2)+1:05d}", "domain": dom, "en_source": en,
                  "hi_post_edited": hi, "hinglish_roman": hg, "mt_error_type": err,
                  "register": rng.choice(["formal","neutral","informal"]), "is_synthetic": True})
with open(f"{OUT}/hinglish-mtpe-synthetic-v1.jsonl","w") as f:
    for r in rows2: f.write(json.dumps(r, ensure_ascii=False)+"\n")
with open(f"{OUT}/hinglish-mtpe-synthetic-v1-sample50.jsonl","w") as f:
    for r in rows2[:50]: f.write(json.dumps(r, ensure_ascii=False)+"\n")
print("D2", len(rows2))

# ---------- D3: agent tool-call trajectories ----------
TOOLS = ["gstin_validate","invoice_validate","hsn_rate_lookup","ifsc_validate","pan_format_check","search_docs","calculate_tax"]
TASKS = ["Validate this supplier invoice before booking ITC",
         "Check whether this GSTIN is well-formed and compute the tax split",
         "Verify bank details and invoice arithmetic for a vendor payment",
         "Screen a batch of purchase invoices for anomalies",
         "Compute GST on an inter-state sale and validate the buyer GSTIN"]
rows3=[]
for i in range(2000):
    n = rng.randint(3,7); steps=[]
    success = rng.random() < 0.82
    for s in range(n):
        t = rng.choice(TOOLS)
        err = (not success) and s==n-1
        steps.append({"step": s+1, "tool": t, "args_summary": f"synthetic_args_{rng.randint(100,999)}",
                      "result": "error: invalid checksum" if err else "ok", "latency_ms": rng.randint(12,900)})
    rows3.append({"id": f"SYN-TRAJ-{i+1:05d}", "task": rng.choice(TASKS), "steps": steps,
                  "outcome": "success" if success else "recovered_failure" if rng.random()<0.5 else "failure",
                  "n_steps": n, "is_synthetic": True})
with open(f"{OUT}/agent-toolcall-trajectories-synthetic-v1.jsonl","w") as f:
    for r in rows3: f.write(json.dumps(r)+"\n")
print("D3", len(rows3))

for fn in ["india-gst-invoice-synthetic-v1.csv","hinglish-mtpe-synthetic-v1.jsonl","agent-toolcall-trajectories-synthetic-v1.jsonl"]:
    h = hashlib.sha256(open(f"{OUT}/{fn}","rb").read()).hexdigest()
    print(fn, h[:16], os.path.getsize(f"{OUT}/{fn}"))
