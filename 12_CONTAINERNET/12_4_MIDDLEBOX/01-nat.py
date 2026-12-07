from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# A home router = routing (r1) + NAT (s1).
# h1 and h2 share ONE public IP: 198.51.100.254.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
r1 = net.addHost('r1', ip=None)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
h3 = net.addHost('h3', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)

# 2. Physical links
net.addLink(h1, r1)    # h1-eth0 - r1-eth0 (private)
net.addLink(h2, r1)    # h2-eth0 - r1-eth1 (private)
net.addLink(r1, s1)    # r1-eth2 - port 1 of s1
net.addLink(h3, s1)    # h3-eth0 - port 2 of s1 (public)

net.start()

# 3. IP configuration of each device
r1.cmd('ip addr add 192.168.1.254/24 dev r1-eth0')
r1.cmd('ip addr add 192.168.2.254/24 dev r1-eth1')
r1.cmd('ip addr add 198.51.100.254/24 dev r1-eth2')
r1.cmd('sysctl -w net.ipv4.ip_forward=1')

h1.cmd('ip addr add 192.168.1.1/24 dev h1-eth0')
h1.cmd('ip route add default via 192.168.1.254')

h2.cmd('ip addr add 192.168.2.1/24 dev h2-eth0')
h2.cmd('ip route add default via 192.168.2.254')

h3.cmd('ip addr add 198.51.100.2/24 dev h3-eth0')

# 4. NAT rules of s1 (the rules have parentheses: they need quotes)
# ct = connection tracking: the table of connections of the Linux kernel,
# the memory of the NAT (private IP:port <-> public IP:port).
# zone=1: our rows go in zone 1, apart from those of the PC (zone 0)
# Out: rewrite source IP and port, save the pair in the table (commit)
s1.cmd("ovs-ofctl add-flow s1 'priority=100,ip,in_port=1,"
       "actions=ct(commit,zone=1,nat(src=198.51.100.254:10000-20000),table=1)'")
# In: look up the table, rewrite destination IP and port back
s1.cmd("ovs-ofctl add-flow s1 'priority=100,ip,in_port=2,"
       "actions=ct(zone=1,nat,table=1)'")
# Then: forward as a normal switch
s1.dpctl('add-flow', 'table=1,actions=NORMAL')

# Try:
#   sh ovs-ofctl dump-flows s1
#   h1 ping -c1 198.51.100.2
#   h3 iperf -s &
#   h1 iperf -c 198.51.100.2 -t 30 &
#   h2 iperf -c 198.51.100.2 -t 30 &
#   sh ovs-appctl dpctl/dump-conntrack zone=1
#   h3 ss -tn
#   h3 kill %iperf
CLI(net)
net.stop()
