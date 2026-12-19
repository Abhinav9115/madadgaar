// 16 kHz PCM16, 20 ms frames. Browser capture runs on the audio thread.
class Capture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = new Int16Array(320);
    this.offset = 0;
    this.acc = 0;
    this.sum = 0;
    this.n = 0;
  }
  process(inputs) {
    const x = inputs[0]?.[0];
    if (!x) return true;
    for (const sample of x) {
      this.acc += 16000;
      this.sum += sample;
      this.n++;
      if (this.acc >= sampleRate) {
        this.frame[this.offset++] = Math.round(
          Math.max(-1, Math.min(1, this.sum / this.n)) * 32767,
        );
        this.acc -= sampleRate;
        this.sum = 0;
        this.n = 0;
        if (this.offset === 320) {
          this.port.postMessage(this.frame.buffer, [this.frame.buffer]);
          this.frame = new Int16Array(320);
          this.offset = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor("madad-capture", Capture);
