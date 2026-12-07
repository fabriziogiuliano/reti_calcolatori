# 12.2 Destination-based vs generalized forwarding

Two ways of forwarding a packet. A **router** decides looking only at the **destination IP** (01, 02, 03). An **OpenFlow switch** decides with **match+action** rules: they can do the same as a router (04), or look at other fields, such as the layer 4 protocol (05): this is **generalized forwarding**.

| File | What it does |
|---|---|
| `01-simple_router.py` | the simplest router: two hosts in two networks of different classes, `r1` in the middle |
| `02-simple_router_high_speed.py` | the same router with links at **10 Gbit/s** (`BufferLink`) and MTU 64000: how fast does `r1` forward? |
| `03-two_routers.py` | two Linux routers, a static route: the **longest prefix match** at work |
| `04-ovs_rules.py` | an OVS switch with an empty table, filled by hand: destination-based forwarding as match+action rules |
| `05-ovs_l4_rule.py` | a normal OVS switch plus one **generalized** rule on the layer 4 protocol: UDP is dropped |

Run the scripts from this folder, with `conda activate cn`. Each one builds the network, writes the tables and opens the CLI; the commands to try are at the end of the script.

Every script has the same three steps: the **devices**, the **physical links**, then the **IP configuration** of each device with `ip addr add` and `ip route add`, as on real machines. Mininet names the interfaces by itself, in the order of the links: from `eth0` on a host (a router is a host with forwarding on), from port 1 on a switch.

The hosts are created with `ip=None`: otherwise Mininet gives each one an automatic address in 10.0.0.0/8, which would mix with our networks. For the same reason, in the CLI use the addresses (`h1 ping 192.168.1.1`), not the names (`h1 ping h2`): Mininet does not know the addresses we assign.

## 1. The simplest router

![Topology of 01](img/simple_router.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 01-simple_router.py
```

Two networks of different classes: `h1` in 10.0.0.0/8 (class A), `h2` in 192.168.1.0/24 (class C). `h1` cannot reach `h2` directly: 192.168.1.1 is not in its network, so it sends the packet to its **default gateway**, `r1`. `r1` has one interface in each network, and its table (in the figure) has one row for each:

| Destination | Port | Line in `01-simple_router.py` |
|---|---|---|
| 10.0.0.0/8 | `r1-eth0` | `r1.cmd('ip addr add 10.0.0.254/8 dev r1-eth0')` |
| 192.168.1.0/24 | `r1-eth1` | `r1.cmd('ip addr add 192.168.1.254/24 dev r1-eth1')` |

No route is written by hand: when an interface gets an address, Linux adds the **connected** row of its network by itself. `sysctl -w net.ipv4.ip_forward=1` turns the host `r1` into a router: without it, `r1` drops the packets that are not for itself.

```
containernet> h1 ip route
containernet> h1 ping -c1 192.168.1.1
containernet> r1 ip route get 192.168.1.1
```

`h1 ip route` shows the two rows of a host: its network, and `default via 10.0.0.254`. The ping works, with `ttl=63`: one router crossed. `ip route get` tells which row `r1` uses: the only key of the table is the **destination IP**.

### How fast does the router forward?

![Topology of 02-simple_router_high_speed](img/simple_router_high_speed.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 02-simple_router_high_speed.py
```

The same network, with two `BufferLink`s at 10 Gbit/s ([buffer_link.py](buffer_link.py), explained in [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 13). `r1` does its work **once per packet**: look up the table, decrease the TTL, write the new header. At 10 Gbit/s with packets of 1500 bytes they are 830 000 per second, and the CPU gives up before the link. With bigger packets, fewer packets per second: the script sets the MTU of every interface to 64000 (`ip link set dev ... mtu`, the same at both ends of each link).

```
containernet> h1 ping -c2 -M do -s 63972 192.168.1.1
containernet> h2 iperf -s -u -i 1 -l 64000 -w 16M &
containernet> h1 iperf -c 192.168.1.1 -u -i 1 -t 10 -b 11g -l 63972
containernet> r1 ip -s link show r1-eth1
```

The ping of 64000 bytes passes without fragments (`-M do`). `h1` sends 11 Gbit/s, `h2` receives **9.99 Gbit/s**: the link is full, the rest (~9%) is lost in the buffer. The *Server Report* printed by the client says `(0%)`, always, even at 25% loss: iperf 2.2.1 probably divides `lost/total` between integers (0 whenever lost < total). Read the two numbers `lost/total`, or the output of the server, which is correct. `r1 ip -s link` counts the packets forwarded: ~196 000 in 10 s, about 20 000 per second.

| MTU (bytes) | iperf `-l` | packets/s at 10 Gbit/s | one UDP flow |
|---|---|---|---|
| 1500 (Ethernet) | 1472 | ~830 000 | ~6 Gbit/s |
| 9000 (jumbo frames) | 8972 | ~140 000 | ~8.4 Gbit/s |
| **64000** (veth: up to 65535) | 63972 | ~19 500 | **10 Gbit/s** |

The `-l` of the server must be as big as the datagrams: otherwise the server cuts them and measures less than what arrives.

## 2. Two routers: longest prefix match

![Topology of 03](img/two_routers.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 03-two_routers.py
```

`h1` and `h2` are on `r1`, `h3` is on `r2`. `r1` has **one static route** for all the rest of the campus: `10.0.0.0/16 via r2`. Its table:

| Destination | Port |
|---|---|
| 10.0.1.0/24 | `r1-eth0` (`h1`) |
| 10.0.2.0/24 | `r1-eth1` (`h2`) |
| 192.168.12.0/30 | `r1-eth2` (`r2`) |
| 10.0.0.0/16 | `r1-eth2` (`r2`) |

The first three rows are connected, as in 01. The link between the routers is a /30: 4 addresses, 2 usable (`r1` = .1, `r2` = .2), the usual choice for a point-to-point link. The last one is new: a **static route** written by hand, with a **next hop** (`via`), another router: `r1.cmd('ip route add 10.0.0.0/16 via 192.168.12.2')`. The /16 **overlaps** with 10.0.2.0/24: which row does `r1` use for each destination?

| Packet to | Rows that match | Winner | Port |
|---|---|---|---|
| 10.0.2.1 (`h2`) | 10.0.2.0/24, 10.0.0.0/16 | /24, the longest | `r1-eth1` |
| 10.0.3.1 (`h3`) | 10.0.0.0/16 | /16, the only one | `r1-eth2` |

```
containernet> r1 ip route get 10.0.2.1
containernet> r1 ip route get 10.0.3.1
containernet> h1 ping -c1 10.0.2.1
containernet> h1 ping -c1 10.0.3.1
```

`ip route get` prints the entry chosen: `dev r1-eth1` for `h2`, `via 192.168.12.2` for `h3`. The TTL of the reply counts the routers: `ttl=63` from `h2` (one router), `ttl=62` from `h3` (two).

## 3. The same forwarding as match+action rules

![Topology of 04 and 05](img/link.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 04-ovs_rules.py
```

`h1` (10.0.0.1/24) and `h2` (10.0.0.2/24) on the switch `s1`. It is the default switch of [12_0](../12_0_INSTALL/): without a controller its table is **empty**, and a packet that matches no rule is **dropped**. The script fills the table by hand:

| Match | Action |
|---|---|
| `arp,in_port=1` | `output:2` |
| `arp,in_port=2` | `output:1` |
| `ip,nw_dst=10.0.0.1` | `output:1` |
| `ip,nw_dst=10.0.0.2` | `output:2` |

The two `ip` rules are the table of a router written as match+action: **destination** → match on `nw_dst`, **port** → action `output`. Nothing passes unless a rule says so, ARP too: the two `arp` rules let the hosts find each other's MAC.

```
containernet> h1 ping -c3 10.0.0.2
containernet> sh ovs-ofctl dump-flows s1
```

The ping works, and `dump-flows` shows the four rules with their packet counters (`n_packets`).

## 4. Generalized forwarding: a rule on the layer 4 protocol

```bash
sudo "$CONDA_PREFIX/bin/python" 05-ovs_l4_rule.py
```

The network of 04, but `s1` is an `OVSBridge`, the switch of [12_0](../12_0_INSTALL/) that works on its own: its table already has one rule, `priority=0,actions=NORMAL`, "forward as a normal switch" (ARP included, see below). The script adds **one** rule:

| Priority | Match | Action |
|---|---|---|
| 100 | `udp` | `drop` |
| 0 | anything | `NORMAL` |

`udp` is `ip,nw_proto=17`: the match is on the **transport protocol**, a layer 4 field. With priority 100 the rule is checked first: a UDP packet is dropped, every other packet falls to the `NORMAL` rule and passes.

```
containernet> sh ovs-ofctl dump-flows s1
containernet> h1 ping -c1 10.0.0.2
containernet> sh ovs-appctl fdb/show s1
containernet> h2 iperf -s &
containernet> h1 iperf -c 10.0.0.2 -t 3
containernet> h2 kill %iperf
containernet> h2 iperf -s -u &
containernet> h1 iperf -u -c 10.0.0.2 -t 3
containernet> h2 kill %iperf
```

**What does `NORMAL` do?** It makes `s1` behave as a classic **Ethernet switch** (layer 2), the one of any LAN. For each frame it:

1. **learns**: it writes the source MAC in the **MAC table**, with the port the frame came from;
2. **forwards** by destination MAC: if the MAC is in the table, only to its port; if it is unknown or broadcast (the ARP request), to every other port (**flooding**).

A ping from `h1` to `h2`, step by step:

![NORMAL and the MAC table](img/normal_mac_table.svg)

In 04 you wrote the table: forwarding on `nw_dst` (IP), and two rules for ARP. With `NORMAL` the switch builds its table by itself, from the MACs it sees: no rule for ARP, none for IP. What it learns is not in the flow table, so `dump-flows` does not show it: it is in the MAC table, printed by `fdb/show` (one row per MAC, with its port):

```
 port  VLAN  MAC                Age
    1     0  a2:5e:...:01         3
    2     0  6e:1b:...:02         3
```

In OpenFlow terms, `NORMAL` means "I do not decide for this packet: do as a traditional switch". Here the `udp` rule decides for UDP; everything else goes to `NORMAL`.

The ping and TCP work. UDP gets no report from the server (`did not receive ack of last datagram`), and the `n_packets` of the `udp` rule counts the dropped datagrams.

**A routing table cannot express this rule:** its only key is the destination IP, and every packet to 10.0.0.2 gets the same treatment, TCP or UDP. Linux can still filter by protocol, but with a **separate** mechanism (`iptables`/`nftables`), with its own rules and syntax. With match+action, forwarding and filtering are rules in the same table, and they differ only in the fields they match: layer 2 (MAC), layer 3 (IP addresses) or layer 4 (protocol, ports).

## Enter a host

To open a shell inside `h1` or `h2` from another terminal, use `mnexec` as in [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md#2-one-window-per-host-with-mnexec).

## Exercises

1. In 01, turn off forwarding on `r1` (`r1 sysctl -w net.ipv4.ip_forward=0`). Does `h1` still reach `r1` (10.0.0.254)? And `h2`?
2. In 03, delete the /16 on `r1` (`r1 ip route del 10.0.0.0/16`). Which pings from `h1` still work?
3. In 03, replace the /16 on `r1` with a /24 route for `h3`. Why is the /16 better when `r2` has thousands of subnets behind it?
4. In 04, delete the two `arp` rules (`sh ovs-ofctl del-flows s1 arp`) and empty the ARP cache of `h1` (`h1 ip neigh flush all`). Does the ping still work?
5. In 05, drop only the UDP traffic of iperf (port 5001): other UDP traffic must pass.
6. In 05, drop TCP instead of UDP. Does the ping still work?
7. In 05, delete all the rules (`sh ovs-ofctl del-flows s1`). What happens to the ping, and why?

<details>
<summary>Solutions</summary>

1. `h1 ping 10.0.0.254` works: the packet is for `r1` itself. `h1 ping 192.168.1.1` fails: `r1` receives it but does not forward it.
2. Only `h1 ping 10.0.2.1`: the /24 of `h2` is connected. Towards `h3`: `Network is unreachable`, no entry matches.
3. `r1 ip route add 10.0.3.0/24 via 192.168.12.2`. The /16 is one entry for any number of subnets behind `r2`: it is **aggregation**, and it works only because the longest prefix match lets the local /24 win.
4. No: `h1` asks for the MAC of 10.0.0.2 with an ARP request, and `s1` drops it. Without the MAC, `h1` cannot send the IP packet.
5. `sh ovs-ofctl del-flows s1 udp`, then `sh ovs-ofctl add-flow s1 "priority=100,udp,tp_dst=5001,actions=drop"`.
6. `sh ovs-ofctl del-flows s1 udp`, then `sh ovs-ofctl add-flow s1 "priority=100,tcp,actions=drop"`. The ping works: it is ICMP, not TCP.
7. The ping fails: `del-flows` deletes the `NORMAL` rule too, and a packet that matches no rule is dropped. It is the empty table of 04, before the rules.

</details>
