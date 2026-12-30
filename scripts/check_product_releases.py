#!/usr/bin/env python3
"""Report release drift without rewriting editorial status or publishing."""
import json
import os
import re
import urllib.request
from pathlib import Path
import yaml

catalog = yaml.safe_load((Path(__file__).resolve().parent.parent/'Orz/data/showcase.yaml').read_text())
headers={'Accept':'application/vnd.github+json','User-Agent':'jokerhub-release-audit'}
if os.getenv('GH_TOKEN'):headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
issues=0
for group in catalog['groups']:
    for product in group['products']:
        current=str(product.get('status',''))
        repo=product.get('repo')
        if not repo or not re.fullmatch(r'v?\d+(?:\.\d+){1,3}',current):continue
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://api.github.com/repos/{repo}/releases/latest',headers=headers),timeout=12) as response:
                latest=json.load(response)['tag_name']
        except (OSError,KeyError,ValueError) as exc:
            print(f'::warning::Release unavailable: {repo} ({type(exc).__name__})');issues+=1;continue
        if latest.lstrip('v')!=current.lstrip('v'):
            print(f'::warning::Release drift {repo}: listed {current}, latest {latest}');issues+=1
print(f'Release audit: {issues} warning(s); editorial status and website not modified')
