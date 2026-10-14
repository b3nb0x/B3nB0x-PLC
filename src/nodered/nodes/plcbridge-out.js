module.exports = function (RED) {
  'use strict';

  function PlcBridgeOut(config) {
    RED.nodes.createNode(this, config);
    const node = this;
    node.broker = RED.nodes.getNode(config.broker);
    const topic = `plcbridge/${config.device}/set/${config.register}`;

    if (!node.broker) {
      node.error('No MQTT broker configured');
      return;
    }
    node.broker.register(node);
    node.on('input', function (msg) {
      let payload = msg.payload;
      if (typeof payload === 'boolean') {
        payload = payload ? 'ON' : 'OFF';
      }
      node.broker.publish(topic, String(payload), { qos: 1, retain: false });
    });
    node.on('close', function () {
      if (node.broker) node.broker.deregister(node);
    });
  }
  RED.nodes.registerType('plcbridge-out', PlcBridgeOut);
};
