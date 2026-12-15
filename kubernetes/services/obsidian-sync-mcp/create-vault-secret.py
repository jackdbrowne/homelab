"""Create the MCP vault Secret locally after the first LiveSync completes."""
import getpass
import json
import subprocess
import sys

print('Run only after the Obsidian plugin has initialized and synced the vault.')
vault_name = input('Exact Obsidian vault name: ').strip()
passphrase = getpass.getpass('LiveSync end-to-end encryption passphrase: ')
recovery_code = getpass.getpass('LiveSync ID recovery code (Enter if not applicable): ')
if not vault_name or not passphrase:
    sys.exit('Vault name and passphrase are required; no Secret created.')
if recovery_code and not recovery_code.startswith('sls-id-v1:'):
    sys.exit('The ID recovery code must start with sls-id-v1:; no Secret created.')
data = {'vault-name': vault_name, 'passphrase': passphrase}
if recovery_code:
    data['recovery-code'] = recovery_code
secret = {'apiVersion': 'v1', 'kind': 'Secret',
          'metadata': {'name': 'obsidian-vault-config', 'namespace': 'obsidian-livesync'},
          'type': 'Opaque', 'stringData': data}
subprocess.run(['kubectl', 'create', '-f', '-'], input=json.dumps(secret), text=True, check=True)
