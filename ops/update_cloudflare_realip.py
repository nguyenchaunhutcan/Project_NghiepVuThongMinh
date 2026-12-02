#!/usr/bin/env python3
"""Refresh the pinned trusted Cloudflare CIDRs. Review/build/deploy Nginx afterwards."""
import ipaddress
import subprocess
from pathlib import Path

def main():
    networks = []
    for version in (4, 6):
        result = subprocess.run(['curl', '-fsSL', '--max-time', '20', f'https://www.cloudflare.com/ips-v{version}'], capture_output=True, text=True, check=True)
        parsed = [ipaddress.ip_network(line.strip()) for line in result.stdout.splitlines() if line.strip()]
        if len(parsed) < 5 or any(item.version != version or item.prefixlen == 0 for item in parsed):
            raise ValueError('Unexpected Cloudflare IP list; existing config preserved')
        networks.extend(parsed)
    target = Path(__file__).resolve().parents[1] / 'frontend/cloudflare-realip.conf'
    content = '# Trusted official Cloudflare networks; refresh with ops/update_cloudflare_realip.py.\n'
    content += ''.join(f'set_real_ip_from {item};\n' for item in networks)
    content += 'real_ip_header CF-Connecting-IP;\nreal_ip_recursive off;\n'
    temporary = target.with_suffix('.conf.tmp')
    temporary.write_text(content)
    temporary.replace(target)
    print(f'Updated {len(networks)} trusted CIDRs. Review and deploy the Nginx config to apply.')

if __name__ == '__main__':
    main()
