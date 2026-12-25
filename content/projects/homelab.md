---
title: Proxmox homelab
summary: "I turned an old Dell into a router and home server with one Ethernet port, three VLANs and WireGuard access."
---

I had a Dell Inspiron with a broken screen, 8 GB of RAM and a 256 GB SSD. I wanted somewhere to run my Linux servers and a way to get back into them when I was away from home.

## one ethernet port, three networks

I installed Proxmox VE and bridged the laptop's only Ethernet adapter to an OPNsense VM. OPNsense handled routing, DHCP and the firewall rules between three VLANs.

| Network | What I kept there |
| --- | --- |
| Personal | My everyday devices |
| Services | Pi-hole, Nginx and Jellyfin |
| Security | Machines I used for testing |

I wanted to reach Jellyfin from my own devices without giving a test machine the same access. Keeping those machines on a separate VLAN let me make that decision in OPNsense.

## getting in from outside

With 8 GB to share, I used LXC containers for the Linux services. WireGuard got its own container. I forwarded its UDP port through OPNsense and used dynamic DNS so I could keep the same VPN address when my home IP changed.

[Read the build notes and see the network diagrams]({{< relref "/posts/headless-homelab" >}})

## configuration files

The laptop's chipset failed and I reused the SSD. I recreated these examples from memory.

- [Proxmox bridge](/posts/headless-homelab/interfaces.example) and [guest network settings](/posts/headless-homelab/guests.txt)
- WireGuard [server](/posts/headless-homelab/gateway.conf.example) and [client](/posts/headless-homelab/client.conf.example)

[← All projects]({{< relref "/projects" >}})
