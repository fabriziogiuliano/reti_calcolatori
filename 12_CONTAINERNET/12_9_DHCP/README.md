# 12.9 DHCP

Kurose & Ross: Ch. 4, Sec. 4.3.3 (obtaining a host address: DHCP).

In the other labs every address is written by hand. Here the hosts start with **no address** and ask for one: in each LAN a **DHCP server** (`dnsmasq`) gives an address from a pool, the mask and the default gateway. A client with a known MAC always gets the same address (a **reservation**). The two LANs are joined by the two SDN routers of [12_7_REST_ROUTER](../12_7_REST_ROUTER/README.md).

![Topology of 01-dhcp](img/dhcp.svg)

| File | What it does |
|---|---|
| `01-dhcp.py` | the network of the figure; starts the two DHCP servers, then the clients; two ping tests, then the CLI |
| `rest_router.py` | the controller of the two routers (a copy of the one of 12_7) |
| `run_controller.py` | starts the controller |

## Before you start

Containernet and `os-ken` installed as in [12_0_INSTALL](../12_0_INSTALL/) and [12_7_REST_ROUTER](../12_7_REST_ROUTER/README.md). Then, once, the DHCP server:

```bash
sudo apt install dnsmasq-base
```

Install `dnsmasq-base`, **not** `dnsmasq`: `dnsmasq-base` is only the program, `dnsmasq` also starts a system service that would answer on the network of the machine. Check that no dnsmasq is running before the lab: `pgrep -a dnsmasq` must print nothing.

The DHCP client is `dhcpcd`, the one of Ubuntu: it is already on Ubuntu 26.04 (package `dhcpcd-base`). If it is missing: `sudo apt install dhcpcd-base`.

## 1. Run it

From this folder, in two terminals with `cn` active:

```bash
python run_controller.py rest_router                # terminal 1: the controller
sudo "$CONDA_PREFIX/bin/python" 01-dhcp.py          # terminal 2: the network
```

The script configures the routers via REST (as in 12_7), starts `dnsmasq` on `d1` and `d2`, then `dhcpcd` on the four clients. Each client prints the steps of its lease:

```
dhcpcd-10.3.0 starting
h1-eth0: soliciting a DHCP lease
h1-eth0: offered 192.168.1.10 from 192.168.1.2
h1-eth0: probing address 192.168.1.10/24
h1-eth0: leased 192.168.1.10 for 600 seconds
h1-eth0: adding route to 192.168.1.0/24
h1-eth0: adding default route via 192.168.1.1
```

`soliciting` is the DISCOVER, `offered` the OFFER, `leased` the ACK. `probing`: before using the address, the client asks with ARP whether another host already has it. Then `dhcpcd` writes the address and the default route, with the values of the server:

| Host | MAC | Address | Default gateway |
|---|---|---|---|
| `h1` | `00:00:00:00:01:10` (fixed) | 192.168.1.10 (reserved) | 192.168.1.1 |
| `h2` | random | one of 192.168.1.100 – .150 | 192.168.1.1 |
| `h3` | `00:00:00:00:02:10` (fixed) | 192.168.2.10 (reserved) | 192.168.2.1 |
| `h4` | random | one of 192.168.2.100 – .150 | 192.168.2.1 |

Then the ping tests towards the reserved address of `h1`: from `h2`, in the same LAN, `ttl=64` (no router); from `h4`, in the other LAN, `ttl=62` (two routers).

At the CLI, the lease file of a server: expiry time (seconds since 1970), MAC, IP address, hostname and client id (`*`: none).

```
containernet> sh cat /tmp/dnsmasq_lan1.leases
1796941865 c2:8b:62:d2:66:f7 192.168.1.149 * *
1796941844 00:00:00:00:01:10 192.168.1.10 * *
```

As in 12_2 and 12_3, use the addresses in the CLI (`h1 ping 192.168.2.10`), not the names.

## 2. The server: dnsmasq

One `dnsmasq` per LAN. The command is the same for the two LANs: only the number of the LAN `{n}` changes, so the script writes it once and fills it in with `format`:

```python
DNSMASQ = ('rm -f /tmp/dnsmasq_lan{n}.*; dnsmasq --conf-file=/dev/null --port=0'
           ' --interface=d{n}-eth0 --bind-interfaces'
           ' --dhcp-range=192.168.{n}.100,192.168.{n}.150,255.255.255.0,10m'
           ' --dhcp-option=3,192.168.{n}.1 --dhcp-host=00:00:00:00:0{n}:10,192.168.{n}.10'
           ' --log-dhcp --log-facility=/tmp/dnsmasq_lan{n}.log'
           ' --pid-file=/tmp/dnsmasq_lan{n}.pid --dhcp-leasefile=/tmp/dnsmasq_lan{n}.leases')

d1.cmd(DNSMASQ.format(n=1))    # LAN 1: d1-eth0, 192.168.1.x, /tmp/dnsmasq_lan1.*
d2.cmd(DNSMASQ.format(n=2))    # LAN 2: d2-eth0, 192.168.2.x, /tmp/dnsmasq_lan2.*
```

The options, for LAN 1:

| Option | What it does |
|---|---|
| `--conf-file=/dev/null` | no configuration file: everything is on the command line |
| `--port=0` | no DNS server: only DHCP |
| `--interface=d1-eth0 --bind-interfaces` | answer only on the LAN of `d1` |
| `--dhcp-range=first,last,mask,lease` | the pool, the mask and the lease time (10 minutes) |
| `--dhcp-option=3,192.168.1.1` | option 3 of DHCP: the default gateway, `r1` |
| `--dhcp-host=MAC,IP` | the reservation: this MAC always gets this address |
| `--log-dhcp --log-facility=...` | write every DHCP message to a log file |
| `--pid-file=... --dhcp-leasefile=...` | its own pid and lease file |

**The files are shared.** The Mininet hosts have their own network (a network namespace each), but they share the files of the machine. So the two servers need **different** pid, lease and log files, The client has the same problem: by default `dhcpcd` reads `/etc/dhcpcd.conf` and runs hook scripts that write `/etc/resolv.conf` (the DNS of the whole machine), the hostname and the NTP servers. So the script starts it with:

```python
h1.cmd('dhcpcd -4 -L -f /dev/null -c "" h1-eth0')
```

`-4`: only IPv4; `-L`: no link-local address; `-f /dev/null`: no configuration file; `-c ""`: no hook script. Without `-L`, if the server is slow, `dhcpcd` gives itself an address 169.254.x.x (IPv4LL, the same that Windows uses when DHCP does not answer) and the script goes on with it. `dhcpcd` itself sets the address and the routes, and nothing else. Its own files have the name of the interface, which is different for each host: `/run/dhcpcd/h1-eth0-4.pid` and `.sock` (the control socket), `/var/lib/dhcpcd/h1-eth0.lease`.

**One program, many servers.** `dnsmasq` is installed once; each `d1.cmd(...)` starts a separate copy inside the network of that host, which sees only the interfaces of that host.

## 3. The DORA exchange

**The log of dnsmasq.** It is readable only by root: at the CLI use `sh`, which runs as root:

```
containernet> sh cat /tmp/dnsmasq_lan1.log
```

The four messages for `h1`, with the same transaction id (`xid`):

```
dnsmasq-dhcp: 4067013483 DHCPDISCOVER(d1-eth0) 00:00:00:00:01:10
dnsmasq-dhcp: 4067013483 tags: known, d1-eth0
dnsmasq-dhcp: 4067013483 DHCPOFFER(d1-eth0) 192.168.1.10 00:00:00:00:01:10
dnsmasq-dhcp: 4067013483 DHCPREQUEST(d1-eth0) 192.168.1.10 00:00:00:00:01:10
dnsmasq-dhcp: 4067013483 DHCPACK(d1-eth0) 192.168.1.10 00:00:00:00:01:10
```

`known`: the MAC has a reservation. After each OFFER and ACK the log lists the options sent: lease time, T1 (renew after half the lease, 5 min), T2, netmask, broadcast, router.

Each client takes a few seconds: before offering an address of the pool, `dnsmasq` pings it, to check that nobody uses it (about 3 s); then the client checks it again with ARP (`probing address`). Both checks can be skipped, to make the lab faster: `--no-ping` on `dnsmasq`, `-A` on `dhcpcd` (see the comments in the script). With both, the script reaches the CLI in about 7 s instead of 34 s.

**The packets.** In another terminal, `tcpdump` inside `d1` (`mnexec`, as in [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md#2-one-terminal-per-host-with-mnexec)):

```bash
sudo mnexec -a $(pgrep -f "mininet:d1$") tcpdump -n -v -i d1-eth0 port 67 or port 68
```

The type of each message is in option 53:

```
192.168.1.138.68 > 192.168.1.2.67: BOOTP/DHCP, Request from 0a:82:43:e7:b8:29, length 300, xid 0x189aa346
    DHCP-Message (53), length 1: Request
192.168.1.2.67 > 192.168.1.138.68: BOOTP/DHCP, Reply, length 300, xid 0x189aa346
    Your-IP 192.168.1.138
    DHCP-Message (53), length 1: ACK
```

The client uses UDP port 68, the server port 67. A client with no address sends from `0.0.0.0` to `255.255.255.255`. With Wireshark: capture on `sw1-eth1`, the port of `sw1` towards `d1`, with the display filter `dhcp`.

## 4. Renew and release a lease

`dhcpcd` stays in the background to renew the lease. The same command, with an option, talks to it:

```
containernet> h2 dhcpcd -4 -U h2-eth0                     # show the lease
containernet> h2 dhcpcd -4 -n h2-eth0                     # renew
containernet> h2 dhcpcd -4 -k h2-eth0                     # release
containernet> h2 ip -4 addr show h2-eth0                  # no address
containernet> h2 dhcpcd -4 -L -f /dev/null -c "" h2-eth0     # ask again
```

- **show**: the values received from the server: `ip_address`, `subnet_mask`, `routers`, `dhcp_lease_time`, `dhcp_renewal_time` (T1), `dhcp_server_identifier`;
- **renew**: only REQUEST and ACK, in **unicast** to the server: the client already has an address. Without the command, `dhcpcd` does it by itself at T1;
- **release**: a RELEASE to the server; the client removes its address and stops;
- **ask again**: the full DORA, from `0.0.0.0` in broadcast. `h2` usually gets the same address back: the server remembers its MAC.

## 5. Why each LAN has its own server

The DISCOVER goes to `255.255.255.255`: a broadcast, delivered to every host of the LAN, **never** forwarded by a router. The log of the controller (terminal 1) shows it:

```
RestRouter: s1: no route to 255.255.255.255, dropped
```

(the controller calls the routers by their dpid: `s1` is `r1`, `s2` is `r2`). The DISCOVER of `h1` never reaches `d2`, and the log of `d2` has no MAC of LAN 1: `sh grep 00:00:00:00:01:10 /tmp/dnsmasq_lan2.log` prints nothing.

To use one server for many LANs, each router would need a **relay agent**: it receives the DISCOVER and sends it in unicast to the server, with its own address in the field `giaddr`, so that the server picks the pool of that LAN.

The routes of the routers are towards the two LANs, not a default route: the controller of 12_7 does not know broadcast addresses, and with a default route it would send the DISCOVER to the other router.

## 6. Clean

At the end the script releases the leases of the clients (`dhcpcd -k`), stops `dnsmasq` and then the network: they run in the background, and `mn -c` does not stop them.

If the script stops in the middle (Ctrl+C, closed terminal), `dnsmasq` and `dhcpcd` keep running. A `dhcpcd` left running keeps its control socket: a new `dhcpcd ... h1-eth0` would only print `sending commands to dhcpcd process`, the old process would get the command, and the new `h1` would stay with no address. So, before starting the clients, the script stops a `dhcpcd` left by a previous run (`dhcpcd -4 -k`) and removes its lease file: with it, the client would first ask again for the old address. A `dnsmasq` left running does no harm: its network does not exist any more.

To clean by hand, without running the script again:

```bash
sudo dhcpcd -4 -x h1-eth0; sudo dhcpcd -4 -x h2-eth0; sudo dhcpcd -4 -x h3-eth0; sudo dhcpcd -4 -x h4-eth0
sudo pkill -f "dnsmasq --conf-file=/dev/null"
sudo rm -f /var/lib/dhcpcd/h?-eth0.lease
sudo "$CONDA_PREFIX/bin/mn" -c
```

`dhcpcd -x` stops the client of that interface. The `pkill` matches only the dnsmasq of the lab: a plain `pkill dnsmasq` would also stop a dnsmasq of the system (LXD, libvirt).
