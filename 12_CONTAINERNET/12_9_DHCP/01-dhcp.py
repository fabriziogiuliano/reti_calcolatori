from mininet.net import Mininet
from mininet.node import OVSBridge, RemoteController
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# DHCP: in each LAN a server (dnsmasq on d1, d2) gives the addresses to the clients.
# The two LANs are joined by the SDN routers of 12_7: start the controller first.
#
#   LAN 1  192.168.1.0/24   r1 .1   d1 .2   h1 .10 (reserved)   h2 from the pool .100-.150
#   LAN 2  192.168.2.0/24   r2 .1   d2 .2   h3 .10 (reserved)   h4 from the pool .100-.150
#   r1 - r2  10.0.0.0/30    r1 .1, r2 .2
net = Mininet(controller=None)
c0 = net.addController('c0', controller=RemoteController, ip='127.0.0.1', port=6653)

# 1. Devices (ip=None: no address yet)
d1 = net.addHost('d1', ip=None)
h1 = net.addHost('h1', ip=None, mac='00:00:00:00:01:10')    # fixed MAC: reserved address
h2 = net.addHost('h2', ip=None)
d2 = net.addHost('d2', ip=None)
h3 = net.addHost('h3', ip=None, mac='00:00:00:00:02:10')    # fixed MAC: reserved address
h4 = net.addHost('h4', ip=None)
sw1 = net.addSwitch('sw1', cls=OVSBridge, dpid='11')        # LAN 1 switch (dpid 1 is r1)
sw2 = net.addSwitch('sw2', cls=OVSBridge, dpid='12')        # LAN 2 switch (dpid 2 is r2)
r1 = net.addSwitch('r1', protocols='OpenFlow13')            # router: s1 in the controller log
r2 = net.addSwitch('r2', protocols='OpenFlow13')            # router: s2 in the controller log

# 2. Physical links
net.addLink(d1, sw1)
net.addLink(h1, sw1)
net.addLink(h2, sw1)
net.addLink(r1, sw1)
net.addLink(r1, r2)    # the /30
net.addLink(r2, sw2)
net.addLink(d2, sw2)
net.addLink(h3, sw2)
net.addLink(h4, sw2)

net.start()

# 3. The routers, via REST as in 12_7
c0.cmd('curl -s -X POST -d \'{"address": "192.168.1.1/24"}\' http://localhost:8080/router/0000000000000001')
c0.cmd('curl -s -X POST -d \'{"address": "10.0.0.1/30"}\' http://localhost:8080/router/0000000000000001')
c0.cmd('curl -s -X POST -d \'{"address": "10.0.0.2/30"}\' http://localhost:8080/router/0000000000000002')
c0.cmd('curl -s -X POST -d \'{"address": "192.168.2.1/24"}\' http://localhost:8080/router/0000000000000002')
c0.cmd('curl -s -X POST -d \'{"destination": "192.168.2.0/24", "gateway": "10.0.0.2"}\' http://localhost:8080/router/0000000000000001')
c0.cmd('curl -s -X POST -d \'{"destination": "192.168.1.0/24", "gateway": "10.0.0.1"}\' http://localhost:8080/router/0000000000000002')

# 4. The DHCP servers: the same dnsmasq command for each LAN, {n} = number of the LAN
# (options: see the README). The hosts share the files of the machine: each dnsmasq
# has its own files /tmp/dnsmasq_lan{n}.*, removed first.
# Speedup: add --no-ping (no ping of a pool address before offering it) here and -A
# to dhcpcd below: the script reaches the CLI in ~7 s instead of ~34 s.
DNSMASQ = ('rm -f /tmp/dnsmasq_lan{n}.*; dnsmasq --conf-file=/dev/null --port=0'
           ' --interface=d{n}-eth0 --bind-interfaces'
           ' --dhcp-range=192.168.{n}.100,192.168.{n}.150,255.255.255.0,10m'
           ' --dhcp-option=3,192.168.{n}.1 --dhcp-host=00:00:00:00:0{n}:10,192.168.{n}.10'
           ' --log-dhcp --log-facility=/tmp/dnsmasq_lan{n}.log'
           ' --pid-file=/tmp/dnsmasq_lan{n}.pid --dhcp-leasefile=/tmp/dnsmasq_lan{n}.leases')

d1.cmd('ip addr add 192.168.1.2/24 dev d1-eth0')
d1.cmd(DNSMASQ.format(n=1))
d2.cmd('ip addr add 192.168.2.2/24 dev d2-eth0')
d2.cmd(DNSMASQ.format(n=2))

# 5. The clients ask for an address: dhcpcd, the DHCP client of Ubuntu.
# -4: only IPv4; -L: no 169.254.x.x address (IPv4LL) while it waits for the server;
# -f /dev/null -c "": no config file and no hook scripts, which would write
# /etc/resolv.conf and the hostname of the machine (shared by all hosts).
# dhcpcd sets the address and the default route, then stays in the background.
# Speedup: add -A (no ARP check that the address is free), with --no-ping above.
# A dhcpcd left running by an interrupted run (mn -c does not stop it) would block
# this one: -k stops it. Its lease file would make the client ask again for the old
# address, so it is removed too.
h1.cmd('dhcpcd -4 -k h1-eth0')
h2.cmd('dhcpcd -4 -k h2-eth0')
h3.cmd('dhcpcd -4 -k h3-eth0')
h4.cmd('dhcpcd -4 -k h4-eth0')
d1.cmd('rm -f /var/lib/dhcpcd/h1-eth0.lease /var/lib/dhcpcd/h2-eth0.lease'
       ' /var/lib/dhcpcd/h3-eth0.lease /var/lib/dhcpcd/h4-eth0.lease')

print(h1.cmd('dhcpcd -4 -L -f /dev/null -c "" h1-eth0'))
print(h2.cmd('dhcpcd -4 -L -f /dev/null -c "" h2-eth0'))
print(h3.cmd('dhcpcd -4 -L -f /dev/null -c "" h3-eth0'))
print(h4.cmd('dhcpcd -4 -L -f /dev/null -c "" h4-eth0'))

# 6. Ping tests, towards the reserved address of h1
print('*** h2 -> h1, same LAN (ttl=64)')
print(h2.cmd('ping -c1 192.168.1.10'))
print('*** h4 -> h1, the other LAN (two routers: ttl=62)')
print(h4.cmd('ping -c1 192.168.1.10'))

# Try:
#   h2 ip addr show h2-eth0                  (the address from the pool)
#   h2 ip route                              (default via 192.168.1.1: option 3)
#   sh cat /tmp/dnsmasq_lan1.leases          (expiry, MAC, IP of each lease)
#   sh cat /tmp/dnsmasq_lan1.log             (DISCOVER, OFFER, REQUEST, ACK)
#   h2 dhcpcd -4 -U h2-eth0                  (the lease seen by the client)
#   h2 dhcpcd -4 -n h2-eth0                  (renew the lease; -k: release it)

CLI(net)

# dhcpcd and dnsmasq run in the background: release the leases, stop the servers
h1.cmd('dhcpcd -4 -k h1-eth0')
h2.cmd('dhcpcd -4 -k h2-eth0')
h3.cmd('dhcpcd -4 -k h3-eth0')
h4.cmd('dhcpcd -4 -k h4-eth0')

d1.cmd('kill $(cat /tmp/dnsmasq_lan*.pid)')
d2.cmd('kill $(cat /tmp/dnsmasq_lan*.pid)')

net.stop()
