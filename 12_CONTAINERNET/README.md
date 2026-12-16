# 12 Network emulation with Containernet

[Containernet](https://containernet.github.io/) builds a whole network inside one machine: hosts, switches, routers and the links between them, with the bandwidth and the delay you choose. It is [Mininet](http://mininet.org/) plus Docker containers as hosts. The labs of this folder use it to study the **network layer**: OpenFlow switches, SDN controllers, monitoring and routing.

## Before you start

Install Containernet once, following [12_0_INSTALL](12_0_INSTALL/). It creates the conda environment **`cn`** (Python 3.14), separate from the environment `reti_calcolatori` of the other labs.

## Labs

| Folder | Topic | Kurose & Ross |
|---|---|---|
| [12_0_INSTALL](12_0_INSTALL/) | install Containernet on Ubuntu 26.04 (with a patch) and the environment `cn`; first network: without a controller the ping fails, a different switch fixes it | – |
| [12_1_PERFORMANCE](12_1_PERFORMANCE/) | measure the network with ping and iperf (TCP, UDP): bandwidth, delay and loss changed by hand, a bottleneck, two flows sharing it; one terminal per host with `mnexec`. Then the TCP congestion window over the links: bufferbloat, TSO/GSO, `BufferLink`, the optimal buffer for Reno, Cubic and BBR, the traps met when the theory is measured, and a 10 Gbit/s link | 1.4, 3.7, 4.2 |
| [12_2_FORWARDING](12_2_FORWARDING/) | destination-based vs generalized forwarding: a Linux router, two routers with the longest prefix match, the same forwarding as OpenFlow rules written by hand, then a normal OVS switch plus one rule on the layer 4 protocol (UDP dropped) | 4.2, 4.4 |
| [12_3_SUBNET](12_3_SUBNET/) | subnetting: one /24 split into three subnets with different masks (/25, /26, /27), addresses set by hand with `ip addr`, one test host per subnet and ping tests; then two routers joined by a /30 and static routes, and an iperf test with a 100 Mbit/s bottleneck and buffers sized for Reno | 4.3 |
| [12_4_MIDDLEBOX](12_4_MIDDLEBOX/) | middleboxes made of OpenFlow rules: a home router with NAT (one public IP for two private hosts, translation table in the conntrack of OVS) and a firewall that blocks ICMP, UDP or one TCP port | 4.3, 4.4 |
| [12_5_TEMPLATE_CONTROLLER](12_5_TEMPLATE_CONTROLLER/) | the pieces of an SDN controller (os-ken) in a minimal template | 5.5 |
| [12_6_MONITORING](12_6_MONITORING/) | the template becomes a tool: the controller measures bandwidth and delay of every link, every second | 5.5, 5.7 |
| [12_7_REST_ROUTER](12_7_REST_ROUTER/) | an SDN controller turns two switches into routers, configured via REST; [wiki](12_7_REST_ROUTER/docs/README.md) with diagrams | 4.4, 5.5 |
| [12_8_OSPF_FRR](12_8_OSPF_FRR/) | dynamic routing: four FRRouting routers in containers run OSPF (Dijkstra); link failures and costs | 5.2, 5.3 |
| [12_9_DHCP](12_9_DHCP/) | hosts with no address get one from a DHCP server (dnsmasq) in each LAN: pool, gateway, a reservation by MAC; the DORA exchange, renew and release; the DISCOVER does not cross the SDN routers of 12_7 | 4.3 |
| [12_10_FLASK](12_10_FLASK/) | a web server written with Flask on a host of the network, a client with curl on another: routes, GET and POST, JSON, status codes, the client IP seen by the server; the base to build exercises with a server and its clients | 2.2 |
| [12_11_VLAN](12_11_VLAN/) | VLANs in two ways, with the Linux bridge and with Open vSwitch: one switch split into two LANs, then a trunk between two switches with the 802.1Q tags seen in tcpdump; a router on a stick between the VLANs, and the trunk as a bottleneck | 6.4 |

Follow them in order: each lab uses what the previous one introduced.

## Common rules

**Run the scripts with the Python of `cn`.** Mininet needs `sudo`, and `sudo` does not see the active conda environment:

```bash
conda activate cn
sudo "$CONDA_PREFIX/bin/python" script.py
```

**Controller and network are two programs.** In the labs with a controller (12_5, 12_6, 12_7, 12_9) use two terminals: the controller first, without `sudo` (`python run_controller.py <app>`), then the network.

**Clean after an interrupted run.** If a script stops in the middle (Ctrl+C, closed terminal), the next run fails with `File exists` or `already in use`. Clean everything with:

```bash
sudo "$CONDA_PREFIX/bin/mn" -c
```

**Use tmux.** A dropped SSH connection kills the network; inside tmux it keeps running, and you get it back with `tmux attach`.
