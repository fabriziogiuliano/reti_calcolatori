# 6. Running the lab

[← The REST API](05-rest-api.md) · [Home](README.md) · [Next: troubleshooting →](07-troubleshooting.md)

## Before you start

Containernet installed in the conda environment `cn`, as in [12_0_INSTALL](../../12_0_INSTALL). Then add os-ken, once:

```bash
conda activate cn
pip install os-ken==4.2.2
```

## Two terminals

The controller and the network are two separate programs: they talk over TCP, like a real controller and real switches. Use two terminals (or two tmux panes), both in the folder `12_CONTAINERNET/12_7_REST_ROUTER`, both with `conda activate cn`.

```mermaid
flowchart LR
    subgraph T1 [Terminal 1]
        C[python run_controller.py rest_router]
    end
    subgraph T2 [Terminal 2]
        N[sudo python router_topology.py]
    end
    N -- "OpenFlow, TCP 6653" --> C
    N -- "curl, HTTP 8080" --> C
```

### Terminal 1: the controller

```bash
python run_controller.py rest_router
```

No `sudo`: the controller is a normal program. Leave it running. It prints what it does:

```
04:12:01 os_ken.base.app_manager: loading app rest_router
04:12:01 os_ken.base.app_manager: loading app os_ken.controller.ofp_handler
04:12:01 os_ken.base.app_manager: instantiating app rest_router of RestRouter
04:12:01 RestRouter: REST API on http://localhost:8080/router/<dpid>
```

### Terminal 2: the network

```bash
sudo "$CONDA_PREFIX/bin/python" router_topology.py
```

The script builds the network, configures the two routers with six `curl` requests, and opens the Mininet CLI. Each `curl` answers `"result": "success"`.

In **terminal 1** you see the requests and, as soon as there is traffic, the routes:

```
04:12:01 RestRouter: s1: Add address [address_id=1] {'address': '10.1.1.254/24'}
04:12:01 RestRouter: REST "POST /router/0000000000000001 HTTP/1.1" 200 -
...
04:12:08 RestRouter: switch 0000000000000001 connected
04:12:10 RestRouter: s1: route 10.1.1.1 -> port 1 (next hop 00:00:00:00:00:01)
04:12:10 RestRouter: s1: route 192.168.1.2 -> port 2 (next hop 02:00:00:00:00:02)
```

Each switch appears as `connected` **twice**: the script switches it to OpenFlow 1.3 after the start (`ovs-vsctl set Bridge ... protocols=OpenFlow13`), and the switch reconnects. It is normal.

## Try it

At the `mininet>` prompt:

```
mininet> h1 ping -c3 h2
```

```
64 bytes from 192.168.1.2: icmp_seq=1 ttl=62 time=42.3 ms
64 bytes from 192.168.1.2: icmp_seq=2 ttl=62 time=20.3 ms
64 bytes from 192.168.1.2: icmp_seq=3 ttl=62 time=18.8 ms
3 packets transmitted, 3 received, 0% packet loss
```

The first ping is slower: ARP and the controller (see [how the router works](03-how-the-router-works.md)). `ttl=62`: two routers crossed.

Ping the routers:

```
mininet> h1 ping -c2 10.1.1.254
mininet> h2 ping -c2 192.168.1.254
```

Look at the rules (see [the flow rules](04-flow-rules.md)):

```
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s2
```

Ask the controller its configuration, from a third terminal:

```bash
curl http://localhost:8080/router/all
```

Leave the CLI with `exit`. The controller can stay on for the next run: it keeps the configuration and answers `Address already set` to the same requests.

## The speed test

Do the routers forward at the speed of the links? At the `mininet>` prompt:

```
mininet> h2 iperf -s &
mininet> h1 iperf -c 192.168.1.2 -R -i 1 -t 10
mininet> h1 iperf -s -u -p 5002 &
mininet> h2 iperf -c 10.1.1.1 -u -p 5002 -i 1 -t 10 -b 1M
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
mininet> sh tc -s qdisc show dev s1-eth2
```

1. iperf **TCP** from `h2` to `h1`, with `-R`: the server on `h2` sends, the client on `h1` receives and measures. At the sender iperf counts the bytes written in the socket buffer, more than the link carries: measure at the receiver. Expected: a bit less than 1 Mbit/s.
2. iperf **UDP** at 1 Mbit/s: the *Server Report* counts the lost datagrams.
3. The flows of `s1`: the `n_packets` of the routes (`priority=100`) are the packets forwarded by the switch, without the controller.
4. `tc -s qdisc`: packets sent and dropped by the buffer of 20 packets of `s1` towards `s2`.

Real result of the UDP test:

```
[ ID] Interval       Transfer     Bandwidth        Jitter   Lost/Total Datagrams
[  1] 0.0000-10.7936 sec  1.25 MBytes   974 Kbits/sec   0.932 ms 0/894 (0%)
```

974 kbit/s on 1 Mbit/s links, **0 lost** out of 894: after the first packet the traffic flows on the rules of the switches, at the speed of the links.

## At the end

- Ctrl+C in terminal 1 stops the controller.
- If a run was interrupted, clean Mininet with `sudo "$CONDA_PREFIX/bin/mn" -c`.
