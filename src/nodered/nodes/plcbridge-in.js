module.exports = function (RED) {
  'use strict';

  function PlcBridgeIn(config) {
    RED.nodes.createNode(this, config);
    const node = this;
    node.broker = RED.nodes.getNode(config.broker);
    const base = 'plcbridge';
    const topic = `${base}/${config.device}/${config.register}`;

    if (!node.broker) {
      node.error('No MQTT broker configured');
      return;
    }

    node.broker.register(node);
    node.on('input', function (msg) {
      try {
        const data = JSON.parse(msg.payload.toString());
        node.send({ topic: msg.topic, payload: data.value });
      } catch (e) {
        node.warn(`non-JSON payload on ${msg.topic}`);
      }
    });
    node.broker.subscribe(topic, 1, function (topic, payload) {
      node.receive({ topic, payload });
    }, node.id);
    node.on('close', function () {
      if (node.broker) {
        node.broker.unsubscribe(topic, node.id);
        node.broker.deregister(node);
      }
    });
  }
  RED.nodes.registerType('plcbridge-in', PlcBridgeIn);
};
