from mininet.net import Mininet
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The default switch with no controller: its table is empty and it drops
# every packet (as in 12_0). Here we fill the table by hand: destination-based
# forwarding written as match+action rules.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
s1 = net.addSwitch('s1')

# 2. Physical links
net.addLink(h1, s1)    # h1-eth0 - port 1
net.addLink(h2, s1)    # h2-eth0 - port 2

net.start()

# 3. IP configuration of each host: same network
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')

# 4. Rules of s1
# s1.dpctl('add-flow', '<rule>') runs: ovs-ofctl add-flow s1 '<rule>'
# (in the CLI the same command is: sh ovs-ofctl add-flow s1 '<rule>')
# ARP: from port 1 to port 2 and back (the hosts must find each other's MAC)
s1.dpctl('add-flow', 'arp,in_port=1,actions=output:2')
s1.dpctl('add-flow', 'arp,in_port=2,actions=output:1')
# IP: to the port of the destination
s1.dpctl('add-flow', 'ip,nw_dst=10.0.0.1,actions=output:1')
s1.dpctl('add-flow', 'ip,nw_dst=10.0.0.2,actions=output:2')

# Try:
#   h1 ping -c3 10.0.0.2
#   sh ovs-ofctl dump-flows s1
CLI(net)
net.stop()
