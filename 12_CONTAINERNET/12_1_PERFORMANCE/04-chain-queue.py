from mininet.net import Containernet
from mininet.node import OVSBridge
from mininet.link import TCLink
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

net = Containernet(controller=None)

h1 = net.addHost('h1', ip='10.0.0.1')
h2 = net.addHost('h2', ip='10.0.0.2')

s1 = net.addSwitch('s1', cls=OVSBridge)
s2 = net.addSwitch('s2', cls=OVSBridge)

net.addLink(h1, s1)
queue_size = round(20e-3*2*10e6/(1066*8))
net.addLink(s1, s2, cls=TCLink, bw=10, delay='20ms', max_queue_size= queue_size)
net.addLink(s2, h2)

net.start()

# no TSO/GSO: otherwise one packet in the queue can carry several TCP segments,
# and the queue of 50 packets holds about 90 segments
# what TSO/GSO are: https://docs.kernel.org/networking/segmentation-offloads.html
# the command: man ethtool (option -K); current state: ethtool -k <interface>
h1.cmd('ethtool -K h1-eth0 tso off gso off')
h2.cmd('ethtool -K h2-eth0 tso off gso off')
s1.cmd('ethtool -K s1-eth2 tso off gso off')
s2.cmd('ethtool -K s2-eth1 tso off gso off')

CLI(net)
net.stop()
