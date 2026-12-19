import vm from "node:vm";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
for (const rate of [44100, 48000]) {
  let Capture,
    packets = [];
  const scope = {
    sampleRate: rate,
    registerProcessor: (name, fn) => {
      Capture = fn;
    },
    AudioWorkletProcessor: class {
      port = {
        postMessage(data) {
          packets.push(new Int16Array(data));
        },
      };
    },
  };
  vm.runInNewContext(readFileSync("public/pcm.js", "utf8"), scope);
  let node = new Capture();
  for (let i = 0; i < rate; i += 128)
    node.process([[new Float32Array(Math.min(128, rate - i)).fill(0.25)]]);
  assert.equal(packets.length, 50);
  assert(packets.every((a) => a.length === 320 && a.every((v) => v === 8192)));
  console.log(rate + " Hz to PCM16, 50 frames passed");
}
