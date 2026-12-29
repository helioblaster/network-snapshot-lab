"""Compare fictional IPv4 topology and stored endpoint observations offline."""
import argparse
import ipaddress
import itertools
import json
from collections import Counter
from pathlib import Path


def net(cidr):
    result = ipaddress.ip_network(cidr, strict=True)
    if result.version != 4 or result.prefixlen > 30:
        raise ValueError("only IPv4 ordinary LANs with /30 or larger are supported")
    return result


def host(addr):
    result = ipaddress.ip_address(addr)
    if result.version != 4:
        raise ValueError("IPv4 expected")
    return result


def usable(a, n):
    return a in n and a not in (n.network_address, n.broadcast_address)


def unique(rows, key):
    result = {}
    for row in rows:
        name = row[key]
        if not isinstance(name, str) or not name or name in result:
            raise ValueError(f"duplicate or invalid {key}: {name}")
        result[name] = row
    return result


def diagnose(data):
    segments = unique(data["segments"], "id")
    endpoints = unique(data["endpoints"], "id")
    findings = []

    def add(scope, code, reason, evidence):
        findings.append({"scope": scope, "code": code, "reason": reason,
                         "evidence": evidence})

    networks = {key: net(row["cidr"]) for key, row in segments.items()}
    for name, row in sorted(segments.items()):
        if not usable(host(row["gateway"]), networks[name]):
            add(name, "DESIGN_GATEWAY", "Gateway previsto não é host utilizável na sub-rede.", row)
        if not isinstance(row["dns"], list) or not row["dns"]:
            raise ValueError("expected DNS list")
        for addr in row["dns"]:
            host(addr)
    for (a, n1), (b, n2) in itertools.combinations(sorted(networks.items()), 2):
        if n1.overlaps(n2):
            add(a, "OVERLAP", "Sub-redes do plano se sobrepõem; verificar endereçamento.",
                {"a": str(n1), "b": str(n2), "other": b})

    assigned = {}
    for name, row in sorted(endpoints.items()):
        segment = row["segment"]
        if segment not in segments:
            add(name, "UNKNOWN_SEGMENT", "Segmento não consta do plano; comparação inconclusiva.", {"segment": segment})
            continue
        expected = segments[segment]
        n = networks[segment]
        ip = host(row["ip"])
        actual = ipaddress.IPv4Interface(row["interface"])
        if actual.ip != ip:
            add(name, "SNAPSHOT_CONTRADICTION", "IP e interface do mesmo registro divergem.", {"ip": row["ip"], "interface": row["interface"]})
        if not usable(ip, n):
            add(name, "IP_RANGE", "IP não é utilizável no segmento previsto.", {"ip": str(ip), "expected": str(n)})
        elif ip == host(expected["gateway"]):
            add(name, "GATEWAY_COLLISION", "IP observado coincide com o gateway previsto.", {"ip": str(ip)})
        if actual.network != n:
            add(name, "MASK_MISMATCH", "Máscara/rede observada difere do plano.", {"expected": str(n), "observed": str(actual.network)})
        gateway = host(row["gateway"])
        if not usable(gateway, actual.network):
            add(name, "GATEWAY_OFFLINK", "Gateway não é host válido na rede da interface.", {"gateway": str(gateway), "interface_network": str(actual.network)})
        if gateway != host(expected["gateway"]):
            add(name, "GATEWAY_MISMATCH", "Gateway observado diverge do esperado.", {"expected": expected["gateway"], "observed": row["gateway"]})
        if not isinstance(row["dns"], list):
            raise ValueError("DNS observation must be list")
        observed_dns = [str(host(x)) for x in row["dns"]]
        expected_dns = [str(host(x)) for x in expected["dns"]]
        if observed_dns != expected_dns:
            add(name, "DNS_MISMATCH", "Lista ordenada de resolvers diverge do plano.", {"expected": expected_dns, "observed": observed_dns})
        if row["mode"] not in ("static", "dhcp"):
            raise ValueError("unknown address mode")
        if row["mode"] == "dhcp":
            lease = row.get("lease")
            if lease is None:
                add(name, "LEASE_MISSING", "Snapshot de lease ausente; não comprova falta de DHCP.", {})
            else:
                lease_ip = host(lease["ip"])
                lease_gateway = host(lease["gateway"])
                if lease_ip != ip or lease_gateway != gateway:
                    add(name, "LEASE_MISMATCH", "IP/gateway registrados no lease divergem da interface.", {"lease": lease, "observed_ip": str(ip), "observed_gateway": str(gateway)})
        if row.get("dns_answer") is not None:
            query = row["dns_answer"]
            expected_answers = data["dns_records"].get(query["name"])
            if expected_answers is None:
                add(name, "DNS_NO_BASELINE", "Nome não consta da referência; resposta inconclusiva.", {"name": query["name"]})
            else:
                got = {str(host(x)) for x in query["answers"]}
                planned = {str(host(x)) for x in expected_answers}
                if got != planned:
                    add(name, "DNS_ANSWER_MISMATCH", "Endereços do snapshot de resposta diferem do cadastro fictício.", {"name": query["name"], "expected": sorted(planned), "observed": sorted(got)})
        key = segment, str(ip)
        if key in assigned:
            add(name, "DUPLICATE_IP", "Mesmo IP em dois endpoints do segmento; verificar conflito.", {"other": assigned[key], "ip": str(ip), "segment": segment})
        else:
            assigned[key] = name
    return {"summary": {"segments": len(segments), "endpoints": len(endpoints),
                        "findings": len(findings), "by_code": dict(Counter(f["code"] for f in findings))},
            "findings": findings,
            "limitations": "Diagnóstico por snapshots fictícios; divergências são hipóteses, não teste de conectividade nem causa confirmada."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        report = diagnose(json.loads(args.snapshot.read_text(encoding="utf-8")))
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as exc:
        parser.exit(2, f"invalid fixture: {exc}\n")


if __name__ == "__main__":
    main()
