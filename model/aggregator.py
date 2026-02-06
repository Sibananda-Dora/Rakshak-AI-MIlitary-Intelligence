import os
import json
import uuid
import itertools
import math
from datetime import datetime
from typing import List, Tuple, Dict, Any
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# --- CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULT_DIR = os.path.join(DATA_DIR, "result")
FINAL_INTEL_DIR = os.path.join(DATA_DIR, "final_intel")

os.makedirs(FINAL_INTEL_DIR, exist_ok=True)

# --- API KEY ROTATION ---
API_KEYS = []
if os.getenv("GROQ_API_KEY"): API_KEYS.append(os.getenv("GROQ_API_KEY"))
for i in range(1, 10):
    key = os.getenv(f"GROQ_API_KEY{i}")
    if key: API_KEYS.append(key)
API_KEYS = list(set([k for k in API_KEYS if k]))

if not API_KEYS:
    print(" [Aggregator] CRITICAL: No API Keys found.")
    exit(1)

KEY_CYCLE = itertools.cycle(API_KEYS)

def get_groq_client():
    return Groq(api_key=next(KEY_CYCLE))

# --- AGGREGATOR LOGIC ---

class IntelligenceAggregator:
    def __init__(self, risk_threshold=0.6):
        self.risk_threshold = risk_threshold
        self.evidence_log = []
        self.disinformation_log = []
        self.global_stats = {
            "total_files": 0,
            "high_risk_count": 0,
            "locations_involved": set(),
            "fake_attempts": 0
        }

    # --- BAYESIAN MATH HELPER ---
    def bayesian_threat_probability(self, I, P, A, S, prior=0.2):
        """
        Calculate Bayesian probability of threat.
        I=Identity, P=Posture, A=Asset, S=Sound, Prior=Base Risk
        """
        # P(Evidence | Threat) * P(Threat)
        threat_likelihood = I * P * A * S * prior

        # P(Evidence | No Threat) * P(No Threat)
        non_threat_likelihood = (1 - I) * (1 - P) * (1 - A) * (1 - S) * (1 - prior)

        # P(Threat | Evidence)
        probability = threat_likelihood / (threat_likelihood + non_threat_likelihood + 1e-9)
        return probability

    def calculate_file_risk(self, data: dict) -> Tuple[float, List[str]]:
        reasons = []
        
        # 0. DISINFORMATION CHECK
        visual_data = data.get("visual_data") or {}
        audio_data = data.get("audio_data") or {}
        is_fake_vis = visual_data.get("is_manipulated", False)
        is_fake_aud = audio_data.get("is_synthetic", False)

        if is_fake_vis or is_fake_aud:
            return 0.0, [" DISINFORMATION DETECTED"]

        # --- 1. EXTRACT RAW DATA ---
        vis = visual_data
        aud = audio_data
        txt = data.get("text_data") or {}
        
        # --- 2. MAP TO PROBABILITIES (0.0 to 1.0) ---
        
        # I = Identity Likelihood
        force_id = str(vis.get("force_identification", "")).lower()
        if "irregular" in force_id or "hostile" in force_id:
            I = 0.9; reasons.append("Identity: Irregular Hostile (0.9)")
        elif "regular" in force_id:
            I = 0.4; reasons.append("Identity: Regular Military (0.4)")
        elif "civilian" in force_id:
            I = 0.1
        else:
            I = 0.5 # Unknown

        # P = Posture Likelihood
        posture = str(vis.get("threat_posture", "")).lower()
        summary = str(data.get("summary", "")).lower()
        
        if any(x in posture or x in summary for x in ["aiming", "firing", "active", "combat"]):
            P = 0.9; reasons.append("Posture: Active Engagement (0.9)")
        elif "armed" in posture:
            P = 0.6; reasons.append("Posture: Passive Armed (0.6)")
        else:
            P = 0.2 # Unarmed

        # A = Asset Likelihood
        detections = [str(x).lower() for x in vis.get("object_detection", [])]
        heavy_assets = ["tank", "bunker", "rocket", "missile", "mortar"]
        
        if any(w in d for d in detections for w in heavy_assets):
            A = 0.8; reasons.append("Asset: Heavy Weaponry (0.8)")
        elif any("gun" in d or "rifle" in d for d in detections):
            A = 0.6; reasons.append("Asset: Small Arms (0.6)")
        else:
            A = 0.5 # No assets

        # S = Sound/Audio Likelihood
        if aud.get("gunshot_classification") == "Detected":
            S = 0.9; reasons.append("Audio: Gunshot Confirmed (0.9)")
        elif aud.get("screams_panic"):
            S = 0.7; reasons.append("Audio: Panic (0.7)")
        else:
            S = 0.5 # Silence/Unknown

        # Base Prior (Adjust based on Text intel)
        urgency = str(txt.get("sentiment_urgency", "")).lower()
        prior = 0.2
        if "critical" in urgency: prior = 0.5

        # --- 3. CALCULATE BAYESIAN PROBABILITY ---
        final_prob = self.bayesian_threat_probability(I, P, A, S, prior)
        
        return round(final_prob, 4), reasons

    def ingest_data(self):
        print(f"   [Aggregator] Scanning recursive: {RESULT_DIR}")
        for root, dirs, files in os.walk(RESULT_DIR):
            for file in files:
                if file.endswith("_RESULT.json"):
                    try:
                        with open(os.path.join(root, file), 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            
                            # Use Bayesian Calc Here
                            score, indicators = self.calculate_file_risk(data)
                            loc = data.get("file_metadata", {}).get("place", "Unknown")
                            
                            evidence = {
                                "file_name": data.get("file_name"),
                                "type": data.get("file_type"),
                                "location": loc,
                                "timestamp": data.get("timestamp"),
                                "risk_score": score,
                                "indicators": indicators,
                                "raw_summary": data.get("summary", "No summary")[:300]
                            }
                            
                            if "DISINFORMATION" in str(indicators):
                                self.disinformation_log.append(evidence)
                                self.global_stats["fake_attempts"] += 1
                            else:
                                self.evidence_log.append(evidence)
                                self.global_stats["total_files"] += 1
                                if loc != "Unknown": self.global_stats["locations_involved"].add(loc)
                                if score >= self.risk_threshold: self.global_stats["high_risk_count"] += 1
                                
                    except Exception as e: print(f"   [Error reading {file}]: {e}")

    def generate_situation_report(self):
        sorted_evidence = sorted(self.evidence_log, key=lambda x: x['risk_score'], reverse=True)
        global_risk = sorted_evidence[0]['risk_score'] if sorted_evidence else 0.0
        
        print(f"   [Aggregator] Highest Bayesian Threat Probability: {global_risk*100:.1f}%")

        context_str = f"METRICS: Files: {self.global_stats['total_files']}, High Risk: {self.global_stats['high_risk_count']}, Fakes: {self.global_stats['fake_attempts']}\nEVIDENCE:\n"
        for ev in sorted_evidence[:10]:
            context_str += f"- [{ev['type'].upper()}] {ev['file_name']} (Loc: {ev['location']}) | Prob: {ev['risk_score']:.2f}\n  Factors: {ev['indicators']}\n  Summary: {ev['raw_summary']}\n\n"

        prompt = f"""
        You are a Strategic Intelligence AI Advisor.
        
        DATA (Bayesian Probabilities):
        {context_str}
        
        INSTRUCTIONS:
        1. **Situation Status:** Define headline.
        2. **Briefing:** Synthesize events.
        3. **Key Threats:** List verified threats.
        4. **Strategic Options:** Detailed tactical recommendations.

        Output JSON format:
        {{
            "situation_status": "String",
            "risk_level": "LOW / MEDIUM / HIGH / CRITICAL",
            "situation_briefing": "String",
            "key_threats": ["List"],
            "recommended_action": "String"
        }}
        """

        try:
            client = get_groq_client()
            ai_response = json.loads(client.chat.completions.create(model="llama-3.3-70b-versatile", messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"}).choices[0].message.content)
        except Exception as e:
            print(f"   [AI Failed]: {e}")
            ai_response = {"situation_status": "Error", "risk_level": "UNKNOWN"}

        final_output = {
            "report_id": f"SITREP_{uuid.uuid4().hex[:8]}",
            "generated_at": datetime.now().isoformat(),
            "locations_monitored": list(self.global_stats["locations_involved"]),
            "automated_risk_score": global_risk,
            "disinformation_stats": {
                "attempts": self.global_stats["fake_attempts"],
                "flagged_files": [f['file_name'] for f in self.disinformation_log]
            },
            "ai_analysis": ai_response,
            "evidence_ledger": sorted_evidence
        }

        out_path = os.path.join(FINAL_INTEL_DIR, "GLOBAL_SITUATION_REPORT.json")
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(final_output, f, indent=4)
            
        print(f"\nREPORT GENERATED: {out_path}")
        print(f"   Status: {ai_response.get('situation_status')}")
        print(f"   Risk: {ai_response.get('risk_level')}")
        if self.global_stats["fake_attempts"] > 0:
            print(f" WARNING: {self.global_stats['fake_attempts']} Disinformation attempts blocked.")

def main():
    print("\n" + "="*60 + "\n>>> STARTING BAYESIAN AGGREGATOR\n" + "="*60)
    agg = IntelligenceAggregator(risk_threshold=0.6)
    agg.ingest_data()
    if agg.evidence_log: agg.generate_situation_report()
    else: print("   No valid intelligence found.")
    print("="*60)

if __name__ == "__main__":
    main()