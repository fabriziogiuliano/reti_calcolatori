# 12.4 Middleboxes with OpenFlow: NAT and firewall

A **middlebox** sits on the path between two hosts and does more than forwarding: it **changes** packets (NAT) or **drops** some of them (firewall). Both are built here with the **match+action** rules of [12_2](../12_2_FORWARDING/).

| File | What it does |
|---|---|
| `01-nat.py` | NAT: home router = routing (`r1`) + NAT (`s1`), one public IP for two private hosts |
| `02-firewall_icmp.py` | firewall: ICMP dropped, TCP and UDP pass |
| `03-firewall_udp.py` | firewall: UDP dropped, ping and TCP pass |
| `04-firewall_port.py` | firewall: TCP to port 5001 dropped, the rest passes |

Run the scripts from this folder, with `conda activate cn`. The commands to try are at the end of each script.

## Look at the rules of a switch

The flow table of `s1` is read with `ovs-ofctl dump-flows`: one line per rule, with `table`, `priority`, match, `actions` and the counters `n_packets` and `n_bytes`.

```
containernet> s1 ovs-ofctl dump-flows s1
containernet> s1 ovs-appctl dpctl/dump-conntrack zone=1
```

The second command prints the NAT translation table: the connections remembered by `ct` in zone 1 (section 1). From another terminal, open a shell on the switch with `mnexec` and type the same commands:

```bash
sudo mnexec -a $(pgrep -f "mininet:s1$") bash
ovs-ofctl dump-flows s1
```

In the real world the switch is a separate device, and there are three ways:

| Real world | In Mininet |
|---|---|
| enter the switch (`ssh` or console) and run `ovs-ofctl dump-flows br0` there (`br0` = name of the bridge; switches of other vendors have their own CLI) | `mnexec` on `s1`, or `s1 ...` in the CLI |
| ask the switch from remote with OpenFlow: `ovs-ofctl dump-flows tcp:<IP of the switch>:6653` | – |
| ask the **controller**, which wrote the rules (web page or REST API) | no controller here: the rules are written by hand with `ovs-ofctl add-flow` (controllers in 12_5–12_7) |

The command is always `ovs-ofctl dump-flows <switch>`: only the way to reach the switch changes.

## 1. NAT

![Topology of 01](img/nat.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 01-nat.py
```

`h1` and `h2` have **private** addresses, unknown on the Internet. They share **one public IP**, 198.51.100.254, through the home router. A home router does two things, here in two nodes (the figure places each function at its layer): `r1` does the **routing** at L3 (a Linux router, as in 12_2); `s1` is the **middlebox**: a bridge at L2 (`OVSBridge`) that also rewrites IP addresses (L3) and ports (L4), the **NAT**.

**Tables.** An OpenFlow switch has a chain of tables, numbered from 0. Every packet **starts from table 0**; it moves to another table only when an action sends it there (here `table=1` inside `ct`). A rule written without `table=` goes in table 0 (in 12_2 all the rules were there). Here the NAT is in **table 0**, and **table 1** forwards the packet already translated.

![The tables of s1](img/tables.svg)

**What is `ct`.** `ct` = **connection tracking**. A normal OpenFlow rule has no memory: it looks at one packet at a time, and cannot know that a packet is the reply to one seen before. The NAT needs this memory: coming back, it must know to which private host the packet goes. The action `ct` hands the packet to `conntrack`, the module of the Linux kernel that keeps a table of the open connections (the same used by `iptables`). With `nat`, each row of that table is also the **NAT translation table**: private IP and port ↔ public IP and port.

**What is a zone.** The conntrack is **one** for the whole Linux system: it keeps the connections of everything that runs on the PC (browser, ssh...), and `s1` runs on the PC too. A **zone** is a separate section of the conntrack, with its own number: zone 0 is the default, the one of the PC. With `zone=1` our rules write and read their rows in zone 1:

| Zone | Rows | Written by |
|---|---|---|
| 0 | the connections of the PC (browser, ssh...) | the Linux kernel, by itself |
| 1 | the connections translated by the NAT | the rules of `s1` (`ct(zone=1,...)`) |

Both rules must use **the same zone**: the way back looks up the rows where the way out wrote them.

Is the zone needed?

| Case | Role of the zone |
|---|---|
| one NAT, all addresses different (this lab) | **organizational**: the NAT works the same without it; with it, `dump-conntrack zone=1` prints only the NAT table |
| many networks with the **same addresses** on the same machine (e.g. two customers of a cloud, both with 192.168.1.0/24) | **operational**: their connections can be identical (same IPs, same ports); in one table they clash and the NAT sends the reply to the wrong customer. One zone per network keeps them apart |

The rules of `s1` (port 1 = `r1`, port 2 = `h3`):

| Table | Match | Action | Comment |
|---|---|---|---|
| 0 | `ip,in_port=1` | `ct(commit,zone=1,nat(src=198.51.100.254:10000-20000),table=1)` | **going out**: rewrite source IP and port with the public ones, save the pair in the table (`commit`), go on in table 1 |
| 0 | `ip,in_port=2` | `ct(zone=1,nat,table=1)` | **coming back**: look up the table, rewrite destination IP and port back to the private ones, go on in table 1 |
| 0 | anything (priority 0) | `NORMAL` | everything else (ARP): forward as a normal switch. Already there in `OVSBridge` |
| 1 | anything | `NORMAL` | after the NAT: forward as a normal switch |

![The NAT rules](img/nat_rules.svg)

```
containernet> h1 ping -c1 198.51.100.2
containernet> h3 iperf -s &
containernet> h1 iperf -c 198.51.100.2 -t 30 &
containernet> h2 iperf -c 198.51.100.2 -t 30 &
containernet> sh ovs-appctl dpctl/dump-conntrack zone=1
containernet> h3 ss -tn
containernet> h3 kill %iperf
```

`dump-conntrack` prints the translation table, one row per connection. `h3 ss -tn` shows two connections, both from 198.51.100.254, with two different ports.

To see the translation, capture before and after the NAT (two terminals) while `h1` pings `h3`:

```bash
sudo tcpdump -n -i s1-eth1 icmp     # before the NAT: 192.168.1.1
sudo tcpdump -n -i s1-eth2 icmp     # after the NAT:  198.51.100.254
```

## 2. Firewall: block a protocol (ICMP)

![Topology of 02, 03 and 04](img/firewall.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 02-firewall_icmp.py
```

Every packet between the client `h1` and the server `h2` crosses `s1`, the **firewall**: a normal switch (`OVSBridge`, rule `NORMAL`) plus one `drop` rule with a higher priority:

| Priority | Match | Action |
|---|---|---|
| 100 | `icmp` | `drop` |
| 0 | anything | `NORMAL` |

`icmp` is `ip,nw_proto=1`: the **protocol field** of the IP header.

```
containernet> h1 ping -c3 10.0.0.2
containernet> h2 iperf -s &
containernet> h1 iperf -c 10.0.0.2 -t 3
containernet> h2 kill %iperf
containernet> h2 iperf -s -u &
containernet> h1 iperf -u -c 10.0.0.2 -t 3
containernet> h2 kill %iperf
containernet> sh ovs-ofctl dump-flows s1
```

The ping fails, TCP and UDP pass. `n_packets` of the `icmp` rule counts the dropped packets.

## 3. Firewall: block a protocol (UDP)

```bash
sudo "$CONDA_PREFIX/bin/python" 03-firewall_udp.py
```

Same network, rule `priority=100,udp,actions=drop` (`udp` is `ip,nw_proto=17`). Ping and TCP pass, UDP fails: the iperf client gets no report from the server.

## 4. Firewall: block a port

```bash
sudo "$CONDA_PREFIX/bin/python" 04-firewall_port.py
```

Rule `priority=100,tcp,tp_dst=5001,actions=drop`: the match is on the **destination port** (layer 4). Only TCP to port 5001 is dropped.

```
containernet> h2 iperf -s -p 5001 &
containernet> h1 nc -zv -w 2 10.0.0.2 5001
containernet> h2 kill %iperf
containernet> h2 iperf -s -p 5002 &
containernet> h1 nc -zv -w 2 10.0.0.2 5002
containernet> h2 kill %iperf
containernet> h2 iperf -s -u -p 5001 &
containernet> h1 iperf -u -c 10.0.0.2 -p 5001 -t 3
containernet> h2 kill %iperf
```

`nc -zv -w 2` tries to open the TCP connection for 2 seconds: port 5001 `timed out`, port 5002 `succeeded`. UDP to port 5001 passes: the rule matches only `tcp`.

## Exercises

1. In 01, delete the rule of the way back (`sh ovs-ofctl del-flows s1 "ip,in_port=2"`). Does `h1 ping 198.51.100.2` still work? Why?
2. In 01, while the two iperf run, start a third one from `h1`. How many rows does `dump-conntrack` show, and with which public ports?
3. In 02, block only the ping requests (ICMP type 8, `icmp_type=8`) coming from `h1`: `h2` must still be able to ping `h1`.
4. In 04, close port 5001 for UDP too, with one more rule.
5. In 04, block every port except 5001: a rule that drops all TCP, and one with a higher priority that lets 5001 pass.

<details>
<summary>Solutions</summary>

1. No: the replies arrive with destination 198.51.100.254 and nobody translates them back. `NORMAL` delivers them to `r1`, which does not know them: the ping gets no reply.
2. Three rows, two of them from 192.168.1.1, each with its own public port between 10000 and 20000: the NAT tells connections apart by the port, not by the host. With 10001 ports, at most 10001 connections to the same server and port at the same time.
3. `sh ovs-ofctl del-flows s1 icmp`, then `sh ovs-ofctl add-flow s1 "priority=100,icmp,icmp_type=8,in_port=1,actions=drop"`.
4. `sh ovs-ofctl add-flow s1 "priority=100,udp,tp_dst=5001,actions=drop"`.
5. `sh ovs-ofctl del-flows s1 tcp`, then `sh ovs-ofctl add-flow s1 "priority=90,tcp,actions=drop"` and `sh ovs-ofctl add-flow s1 "priority=110,tcp,tp_dst=5001,actions=NORMAL"`. Careful: the replies of the server have **source** port 5001, not destination: they need `priority=110,tcp,tp_src=5001,actions=NORMAL` too.

</details>
