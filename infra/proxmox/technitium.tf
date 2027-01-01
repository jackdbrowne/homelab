locals {
  # Preserve both LAN identities. Confirm CT IDs, hosts and reservations first.
  technitium_lxcs = {
    pve-tdns-01 = {
      role          = "primary"
      fqdn          = "pve-tdns-01.dns.brwn.network"
      management_ip = "192.168.10.11"
    }
    pve-tdns-02 = {
      role          = "secondary"
      fqdn          = "pve-tdns-02.dns.brwn.network"
      management_ip = "192.168.10.12"
    }
  }

  # Prebuilt Hydra release-26.11 nixos.proxmoxLXC.x86_64-linux for lab testing.
  nixos_template = {
    url    = "https://hydra.nixos.org/build/359313623/download/1/nixos-image-lxc-proxmox-26.11pre-git-x86_64-linux.tar.xz"
    sha256 = "3167f0132acf146ecffad3c7918e8ef18fc072cd8518eb93efe258016638bf3b"
  }
}
