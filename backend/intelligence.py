"""Sourced historical cases and a separately labeled public vulnerability feed."""
import json
import os
from pathlib import Path
from datetime import datetime, timezone
import re
from fastapi import APIRouter, Depends
from .security import current_user

router = APIRouter(prefix="/api")
KEV_SOURCE = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
HISTORY = [
    {
        "id": "wannacry",
        "year": 2017,
        "region": "Europe",
        "victim": "UK NHS (global campaign)",
        "type": "Ransomware",
        "origin": "UK NCSC assessed North Korean actors highly likely responsible; exact originating location not established.",
        "impact": "Disrupted healthcare services and appointments.",
        "prevention": [
            "Patch supported systems",
            "Segment networks",
            "Test offline backups"
        ],
        "source": "https://www.ncsc.gov.uk/files/ncsc_nca_report.pdf",
        "location": "United Kingdom",
        "lat": 54.0,
        "lon": -2.0,
        "sector": "Healthcare"
    },
    {
        "id": "equifax",
        "year": 2017,
        "region": "North America",
        "victim": "Equifax and affected consumers",
        "type": "Data breach",
        "origin": "Physical attack origin not established by the cited settlement.",
        "impact": "Personal data of approximately 147 million people exposed.",
        "prevention": [
            "Verify vulnerability remediation",
            "Isolate sensitive databases",
            "Monitor for misuse of identity data"
        ],
        "source": "https://www.ftc.gov/enforcement/refunds/equifax-data-breach-settlement",
        "location": "United States",
        "lat": 33.75,
        "lon": -84.39,
        "sector": "Finance"
    },
    {
        "id": "pipeline",
        "year": 2021,
        "region": "North America",
        "victim": "US pipeline operator",
        "type": "Ransomware",
        "origin": "DarkSide identified; physical origin not established by advisory.",
        "impact": "Critical infrastructure business disruption.",
        "prevention": [
            "Require MFA for remote access",
            "Separate IT and operational networks",
            "Maintain tested isolated backups"
        ],
        "source": "https://www.cisa.gov/sites/default/files/publications/AA21-131A_Darkside_Ransomware.pdf",
        "location": "United States",
        "lat": 38.0,
        "lon": -77.0,
        "sector": "Energy"
    },
    {
        "id": "sony",
        "year": 2014,
        "region": "North America",
        "victim": "Sony Pictures Entertainment",
        "type": "Destructive malware",
        "origin": "FBI attributed the attack to North Korea; exact originating location not established.",
        "impact": "Systems destroyed and corporate and employee information stolen; business operations disrupted.",
        "prevention": [
            "Segment critical networks",
            "Maintain offline backups",
            "Restrict privileged accounts"
        ],
        "source": "https://www.justice.gov/archives/opa/pr/update-sony-investigation",
        "location": "California, United States",
        "lat": 34.05,
        "lon": -118.25,
        "sector": "Media"
    },
    {
        "id": "singhealth",
        "year": 2018,
        "region": "Asia",
        "victim": "SingHealth",
        "type": "Data breach",
        "origin": "Physical source not established by the cited public inquiry.",
        "impact": "Personal information of approximately 1.5 million patients copied; some medication records exposed.",
        "prevention": [
            "Apply strong privileged access controls",
            "Monitor database access",
            "Segment patient systems"
        ],
        "source": "https://www.mddi.gov.sg/newsroom/statement-by-minister-on-govt-response-to-report-of-coi-during-parl-sitting/",
        "location": "Singapore",
        "lat": 1.35,
        "lon": 103.82,
        "sector": "Healthcare"
    },
    {
        "id": "hse",
        "year": 2021,
        "region": "Europe",
        "victim": "Ireland HSE",
        "type": "Ransomware",
        "origin": "Conti ransomware identified by independent review; physical origin not established.",
        "impact": "Health services disrupted and files encrypted; people affected by stolen information.",
        "prevention": [
            "Improve phishing resilience",
            "Test recovery plans",
            "Protect endpoints and segment networks"
        ],
        "source": "https://about.hse.ie/publications/conti-cyber-attack-on-the-hse-independent-post-incident-review/",
        "location": "Ireland",
        "lat": 53.4,
        "lon": -8.0,
        "sector": "Healthcare"
    },
    {
        "id": "medibank",
        "year": 2022,
        "region": "Oceania",
        "victim": "Medibank",
        "type": "Data breach",
        "origin": "The cited regulator announcement does not establish physical attack origin.",
        "impact": "Personal information of millions of Australian customers accessed and subsequently published.",
        "prevention": [
            "Use MFA and access monitoring",
            "Minimize sensitive data retention",
            "Provide identity protection support"
        ],
        "source": "https://www.oaic.gov.au/news/media-centre/oaic-takes-civil-penalty-action-against-medibank",
        "location": "Australia",
        "lat": -25.3,
        "lon": 133.8,
        "sector": "Insurance"
    },
    {
        "id": "aiims",
        "year": 2022,
        "region": "Asia",
        "victim": "AIIMS New Delhi",
        "type": "Ransomware",
        "origin": "Physical source not established by cited government training material.",
        "impact": "Hospital applications disrupted; patient services temporarily handled manually.",
        "prevention": [
            "Segment critical applications",
            "Keep isolated backups",
            "Practice restoration procedures"
        ],
        "source": "https://uaoa.gov.in/sites/default/files/2025-09/Cyber%20Crime%20%26%20Cyber%20Laws.pdf",
        "location": "New Delhi, India",
        "lat": 28.61,
        "lon": 77.21,
        "sector": "Healthcare"
    },
    {
        "id": "british-library",
        "year": 2023,
        "region": "Europe",
        "victim": "British Library",
        "type": "Ransomware",
        "origin": "Physical source not established by cited regulator statement.",
        "impact": "Library services disrupted; significant system restoration required.",
        "prevention": [
            "Secure remote access with MFA",
            "Reduce legacy exposure",
            "Rehearse recovery of essential services"
        ],
        "source": "https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2025/04/statement-on-british-library-s-2023-ransomware-attack/",
        "location": "London, United Kingdom",
        "lat": 51.51,
        "lon": -0.12,
        "sector": "Education & culture"
    },
    {
        "id": "moveit",
        "year": 2023,
        "region": "Europe",
        "victim": "MOVEit-related UK organisations (global campaign)",
        "type": "Supply chain data breach",
        "origin": "Physical source not established by cited NCSC notice.",
        "impact": "Organisations worldwide reported unauthorized access to customer and employee information.",
        "prevention": [
            "Apply vendor updates",
            "Review file transfer logs",
            "Notify affected individuals"
        ],
        "source": "https://www.ncsc.gov.uk/information/moveit-vulnerability",
        "location": "United Kingdom (illustrative affected region)",
        "lat": 52.0,
        "lon": -4.0,
        "sector": "Multiple sectors"
    },
    {
        "id": "transnet",
        "year": 2021,
        "region": "Africa",
        "victim": "Transnet",
        "type": "Ransomware",
        "origin": "Physical origin not established in company report.",
        "impact": "Disrupted South African freight, ports and pipeline operations; manual processes used during restoration.",
        "prevention": [
            "Isolate backups",
            "Separate critical logistics network segments",
            "Exercise manual continuity procedures"
        ],
        "source": "https://www.transnet.net/getFile.ashx?id=846#page=58",
        "location": "South Africa",
        "lat": -29.0,
        "lon": 25.0,
        "sector": "Logistics"
    },
    {
        "id": "brazil-health",
        "year": 2021,
        "region": "South America",
        "victim": "Brazil Ministry of Health",
        "type": "Destructive cyber incident",
        "origin": "Physical origin not established in regulator's report.",
        "impact": "Cloud infrastructure reportedly deleted; ministry stated no evidence of data exfiltration.",
        "prevention": [
            "Restrict cloud administration privileges",
            "Protect backups from deletion",
            "Monitor destructive configuration changes"
        ],
        "source": "https://www.gov.br/anpd/pt-br/centrais-de-conteudo/decisoes-em-processos-sancionadores/relatorio_de_instrucao_5_publico_ocultado.pdf/@@display-file/file#page=7",
        "location": "Brazil",
        "lat": -15.8,
        "lon": -47.9,
        "sector": "Government"
    },
    {
        "id": "costa-rica",
        "year": 2022,
        "region": "North America",
        "victim": "Costa Rica public institutions",
        "type": "Ransomware",
        "origin": "Conti identified by the government's public disclosure; physical origin not established.",
        "impact": "Public digital services including financial systems were disrupted.",
        "prevention": [
            "Require MFA",
            "Protect high-value public systems",
            "Test coordinated disaster recovery"
        ],
        "source": "https://www.hacienda.go.cr/docs/CostaRicaNov2023OC.PDF#page=136",
        "location": "Costa Rica",
        "lat": 9.93,
        "lon": -84.08,
        "sector": "Government"
    }
]

def normalize(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get("vulnerabilities"),list):
        raise ValueError("Invalid KEV catalog")
    rows=payload["vulnerabilities"]
    if not 0<len(rows)<=20000 or payload.get("count")!=len(rows):
        raise ValueError("Invalid KEV count")
    out=[]
    for row in rows:
        if not isinstance(row,dict) or not re.fullmatch(r"CVE-\d{4}-\d{4,}",str(row.get("cveID",""))):
            raise ValueError("Invalid CVE entry")
        item={k:str(row.get(k,""))[:2000] for k in ("cveID","vendorProject","product","vulnerabilityName","dateAdded","requiredAction","knownRansomwareCampaignUse")}
        datetime.strptime(item["dateAdded"],"%Y-%m-%d")
        out.append(item)
    return sorted(out,key=lambda r:(r["dateAdded"],r["cveID"]),reverse=True)

def cache_path():
    return Path(os.environ.get("SENTINEL_KEV_CACHE",str(Path(__file__).parent/"data"/"kev.json")))

@router.get("/intelligence")
def intelligence(user=Depends(current_user)):
    feed={"status":"unavailable","source":KEV_SOURCE,"entries":[],"count":None,"retrieved_at":None}
    try:
        path=cache_path()
        if path.stat().st_size>32*1024*1024: raise ValueError("Cache too large")
        cache=json.loads(path.read_text())
        entries=normalize(cache["payload"])
        stamp=datetime.fromisoformat(cache["retrieved_at"])
        if stamp.tzinfo is None or stamp>datetime.now(timezone.utc): raise ValueError("Invalid timestamp")
        feed.update(status="stale" if (datetime.now(timezone.utc)-stamp).total_seconds()>86400 else "cached",
                    entries=entries[:100],count=len(entries),retrieved_at=stamp.isoformat())
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return {"historical_cases":HISTORY,"kev":feed}
