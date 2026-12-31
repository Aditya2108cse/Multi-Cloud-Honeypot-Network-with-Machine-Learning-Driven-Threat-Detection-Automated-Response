"""Offline, data-only security exercises. No sockets, scanning, or real targets."""
import random
from datetime import timedelta

PROVIDERS=("AWS","Azure","GCP","local")
SERVICES=("ssh","http","https","ftp","telnet","mysql","redis","smb")

def scenario_events(count, scenario, now, seed=None):
    """Return exactly count observations; deliberate correlated groups, random timing and benign noise.
    All IPs are RFC 5737 documentation addresses. A seed allows reproducible fixtures."""
    rng=random.Random(seed)
    groups=["credential","recon","distributed","background"] if scenario=="mixed" else [scenario,"background"]
    sources={g:[f"{prefix}.{i}" for i in rng.sample(range(1,255),4)] for g,prefix in zip(groups,("192.0.2","198.51.100","203.0.113","192.0.2"))}
    if "background" in sources: sources["background"]=[f"203.0.113.{i}" for i in rng.sample(range(100,255), min(40,count))]
    events=[]
    # Ensure a realistic small exercise creates enough evidence for a reviewable finding.
    primary=groups[0]
    anchor=sources[primary][0]
    for i in range(count):
        group=primary if i<min(10,count) else rng.choices(groups,weights=[4 if x!="background" else 3 for x in groups])[0]
        ip=anchor if i<min(10,count) else rng.choice(sources[group])
        provider=rng.choice(PROVIDERS)
        if group=="credential":
            kind,service="login_attempt",rng.choice(("ssh","telnet","mysql","ftp"))
        elif group=="recon":
            kind,service="connection",SERVICES[i%len(SERVICES)] if i<10 else rng.choice(SERVICES)
        elif group=="distributed":
            kind,service=rng.choice(("connection","service_interaction","login_attempt")),rng.choice(SERVICES)
            provider=PROVIDERS[i%len(PROVIDERS)]
        else:
            kind,service="connection",rng.choice(("http","https","ssh"))
        # Recent correlated bursts and lower-rate background in preceding hours.
        seconds=rng.randint(0,180) if group!="background" else rng.randint(0,7200)
        events.append((provider,ip,kind,service,now-timedelta(seconds=seconds),group))
    rng.shuffle(events)
    return events
