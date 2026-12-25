---
title: "how i built a proxmox homelab on a laptop with a broken screen"
date: 2025-09-14
author: "mohdsahlpa"
summary: "One ethernet port, 8 gigs of RAM and a Dell I wanted to tinker with. How I ran OPNsense on Proxmox and got back into the lab from outside."
series: ["homelab"]
tags: ["homelab", "Proxmox", "OPNsense", "WireGuard", "Linux"]
---

i still have the laptop. the SSD is in something else now.

It was a Dell Inspiron 15 N5040 lying around with a broken display. I wanted a homelab, mostly because I wanted to tinker with stuff and be able to get to it even when I wasn't home. I had an Intel 380M, 8 gigs of RAM, no dedicated GPU and exactly one ethernet port to work with.

The display was the easy part. I took the panel off, hinges and all, plugged in a monitor over HDMI, enabled virtualization and booted the Proxmox VE installer off a USB stick. If you're wondering what I did about the laptop going to sleep when I closed the lid, well, there was no lid.

I also took out the 500 GB hard drive and put in a 256 GB SATA SSD. That's 244 GB less space for media, which is worth mentioning since I also ran Jellyfin.

## so where does the second cable go?

I wanted OPNsense to handle routing, DHCP and firewall rules. I ran it as a VM on Proxmox, bridged to the built-in adapter. I used Linux containers (LXC) for the other workloads, including a separate one for WireGuard. I also ran Pi-hole, Nginx, Jellyfin and a couple of Linux servers for dev stuff.

The distinction that mattered here was between the port I could plug a cable into and the interfaces I could give a VM. I could create more of the latter all day. I still had to figure out how traffic from a device outside the laptop would get to the right interface.

> I'm writing this from memory. The three networks and the services are what I ran. I wiped the disk, so I can't check the original settings. The managed switch below is an example. The diagrams, resource budgets, addresses and rules below are a reconstruction. I've picked one way to wire it up so you can follow a packet all the way through.

### one port, three networks

I split things up by what I was comfortable letting them talk to. My personal devices needed access to some services. A machine I was experimenting on had no business opening the Proxmox login page.

```text
                Internet uplink
                       |
               access port 99
             +----------------+
 personal ---| managed switch |--- lab device
 port 10     +----------------+    port 30
                       |
              tagged 10,20,30,99
                       |
           Dell / eno1 / vmbr0
             |         |         |
          tag 99    trunk      tag 20
             |      10,20,30     |
            WAN       LAN      service LXCs
             +----+----+
                  |
             OPNsense VM
```

In this example the switch tags traffic before it gets to the Dell. VLAN 99 just carries the uplink over the same cable. It's separate from the three internal networks. The WAN adapter gets an untagged handoff from Proxmox. The LAN adapter sees the three internal tags and OPNsense gets a VLAN interface for each. A plain unmanaged switch wouldn't give me those port assignments. [OPNsense's VLAN guide](https://docs.opnsense.org/manual/how-tos/vlan_and_lagg.html) has the switch side of this setup.

| Network | Gateway | DHCP pool | What lives here |
|---|---|---|---|
| 10 · personal | 10.10.10.1/24 | .100–.199 | My devices and the Proxmox host at .10 |
| 20 · services | 10.10.20.1/24 | .100–.149 | Pi-hole .2, WireGuard .3, Nginx .4, Jellyfin .5 |
| 30 · security | 10.10.30.1/24 | .100–.149 | Disposable test systems |

[Example Proxmox bridge configuration](interfaces.example) · [Guest network assignments](guests.txt)

The low addresses stay outside the DHCP pools. I want the DNS server to be in the same place tomorrow. I couldn't care less which address a throwaway Linux box gets.

## what fits in 8 gigs?

Here's how I'd budget the memory if I put this back together. The LXC numbers are limits. They don't tell you how much RAM a service actually used.

| Workload | MiB | Why |
|---|---:|---|
| Proxmox and spare capacity | 2,048 | Leave room for the host and disk cache |
| OPNsense VM | 2,048 | Keep the router's memory available even when a dev build gets busy |
| Pi-hole LXC | 512 | DNS filtering |
| WireGuard LXC | 512 | Independent VPN endpoint |
| Nginx LXC | 256 | Serve a small dev site |
| Jellyfin LXC | 1,280 | Start with direct playback |
| Two Linux LXCs | 768 each | Shells and small dev services |
| **Total** | **8,192** | **6,144 MiB for guests** |

I'd check memory pressure and swap activity on the host while starting a build and playing a video. If Jellyfin starts transcoding, I'd check CPU use and playback stalls before throwing more RAM at it. On this box I'd rather stop a dev container than have the router fighting it for resources.

## the first thing i'd try to break is DNS

Say I open a site on my phone. In this reconstruction OPNsense hands the phone an address, a gateway and Pi-hole's address over DHCP. Here's where that DNS query goes.

```text
phone on VLAN 10
    | UDP or TCP 53
    v
OPNsense routes to VLAN 20
    |
    v
Pi-hole 10.10.20.2
    | allowed query, cache miss
    v
Unbound on OPNsense 10.10.20.1
    |
    v
upstream resolution
```

Pi-hole filters queries. OPNsense still handles routing and runs the upstream resolver. Pointing that resolver back at Pi-hole would send the query in circles.

If websites stop loading, I'd try these from a personal device before rebooting anything.

```sh
dig @10.10.20.2 example.org
dig +tcp @10.10.20.2 example.org
```

Then I'd query `10.10.20.1` from the Pi-hole container. If that works and the phone's query never appears in Pi-hole's log, I'd check the DHCP lease and the rule between the two networks first.

### what should actually get through?

These are the IPv4 rules I'd start with, applied on the interface where traffic enters OPNsense. Keep DHCP working on each interface, remove broad default LAN passes and log the denies during testing. [OPNsense documents how it evaluates rules and tracks replies](https://docs.opnsense.org/manual/firewall.html).

| From | Destination | Decision |
|---|---|---|
| Personal | Pi-hole | Allow TCP/UDP 53 |
| Personal | Nginx | Allow TCP 443 |
| Personal | Jellyfin | Allow TCP 8096 |
| Pi-hole | Services gateway | Allow TCP/UDP 53 |
| WireGuard peer via services | Proxmox | Allow TCP 8006 |
| Security | Personal and services | Block and log |
| Any VLAN | Other unmatched inter-VLAN traffic | Deny |

This is a partial policy. Internet egress needs its own rules. If IPv6 is enabled, it needs equivalent restrictions too. Two devices on the same VLAN can talk without crossing OPNsense, so I'd restrict the Proxmox UI on the host itself to my admin device and VPN peer.

**The test I'd keep for the write-up** is a pair of connection attempts to the same listening service.

```sh
nc -vz -w 3 10.10.20.5 8096
```

Run it from the personal network first. It should connect. Repeat from the security VLAN and look for the blocked source address, destination and port in the firewall's live log. A timeout on its own could just mean Jellyfin was down. I'd save both outputs and the matching log entry. I don't have those original results anymore.

## getting back in from outside

I used DDNS, port forwarding and WireGuard. WireGuard ran in its own LXC. The bit I like about this setup is that I could change what I hosted internally without adding another public port for every new thing I tried.

```text
phone on mobile data
    | lab.example.org resolves to WAN IP
    | UDP 51820
    v
OPNsense WAN port forward
    | 10.10.20.3:51820
    v
WireGuard LXC decapsulates the packet
    | 10.77.0.2 -> 10.10.10.10:8006
    v
OPNsense services interface
    | routes to personal VLAN
    v
Proxmox web UI
```

[WireGuard client template](client.conf.example) · [WireGuard LXC template](gateway.conf.example)

For this example I'd use a reachable public IPv4 address, update the DDNS record when it changes and forward UDP 51820 to the container with a matching WAN pass rule. Replace the key placeholders locally. Each device keeps its own private key.

The container needs WireGuard support from the host kernel, permission to create its interface and IPv4 forwarding enabled. Allow the peer to forward only to the host on TCP 8006 and allow established replies. The client routes just the host's address into the tunnel. That route alone doesn't enforce access control.

The easy part to miss is the way back. Without source NAT, Proxmox sees the phone as `10.77.0.2`. It sends the reply to its gateway. OPNsense needs a static route for `10.77.0.0/24` via `10.10.20.3` on the services network to get the reply back to WireGuard.

I'd turn Wi-Fi off on my phone, check for a fresh handshake and then load the Proxmox UI. Those are two separate checks. The tunnel can be up while the return route is wrong.

## i had backups. guess where i kept them.

On the same drive.

I kept backups and configuration files around so I could get back to a working state after messing something up. That's handy when the thing you broke is a config file and you can still read the disk.

Eventually the chipset fried. I still have the Dell, but I wiped the SSD and reused it. That's why I can tell you how I set this up and can't show you the actual firewall rules.

If I do this again, the first thing going on another machine is an encrypted copy of the OPNsense export, the Proxmox network config and the guest backups. Then I'd try restoring them with the original host switched off.

It'd also be nice to have a copy of the instructions somewhere I can get to when the router is down. Especially when the router is the laptop I'm trying to fix.
