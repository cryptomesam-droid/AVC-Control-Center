import json, re
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[3] / "money4band" / "integration-adapter" / "apps.json"

def build_compose(node):
    """One isolated stack per node: tun2socks sidecar + apps sharing its network namespace."""
    apps = json.loads(CATALOG.read_text())
    slug = re.sub(r"[^a-z0-9]+", "-", node.name.lower()).strip("-")
    var = "PROXY_" + slug.upper().replace("-", "_")
    out = [f"# Node: {node.name}. Set {var} (full proxy URL) and each app's credentials in .env",
           "services:", f"  tun-{slug}:", "    image: xjasonlyu/tun2socks:latest",
           "    cap_add: [NET_ADMIN]", "    devices: [/dev/net/tun]",
           "    environment:", f"      PROXY: ${{{var}}}", "      LOGLEVEL: warn", "    restart: unless-stopped"]
    for key in [a.strip() for a in node.apps.split(",") if a.strip() in apps]:
        a = apps[key]
        out += [f"  {key}-{slug}:", f"    image: {a['image']}", f"    network_mode: service:tun-{slug}",
                f"    depends_on: [tun-{slug}]", "    restart: unless-stopped"]
        if a.get("command"):
            out.append("    command: [" + ", ".join(json.dumps(c.replace("{name}", slug)) for c in a["command"]) + "]")
        if a.get("env"):
            out.append("    environment:")
            out += [f"      {k}: {json.dumps(v)}" for k, v in a["env"].items()]
    return "\n".join(out) + "\n"
