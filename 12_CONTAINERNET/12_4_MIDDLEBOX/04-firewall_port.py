from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The firewall of 02, now on a port: only TCP to port 5001 is dropped.
# TCP to another port passes, and so do ping and UDP to port 5001.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)

# 2. Physical links
net.addLink(h1, s1)    # h1-eth0 - port 1 (client)
net.addLink(h2, s1)    # h2-eth0 - port 2 (server)

net.start()

# 3. IP configuration of each host: same network
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')

# 4. Firewall rule: protocol AND destination port (tp_dst, layer 4)
s1.dpctl('add-flow', 'priority=100,tcp,tp_dst=5001,actions=drop')

# Try:
#   sh ovs-ofctl dump-flows s1
#   h1 ping -c1 10.0.0.2                      (ICMP: passes)
#   h2 iperf -s -p 5001 &
#   h1 nc -zv -w 2 10.0.0.2 5001              (TCP 5001: dropped, timed out)
#   h2 kill %iperf
#   h2 iperf -s -p 5002 &
#   h1 nc -zv -w 2 10.0.0.2 5002              (TCP 5002: passes, succeeded)
#   h2 kill %iperf
#   h2 iperf -s -u -p 5001 &
#   h1 iperf -u -c 10.0.0.2 -p 5001 -t 3      (UDP 5001: passes)
#   h2 kill %iperf
CLI(net)
net.stop()
