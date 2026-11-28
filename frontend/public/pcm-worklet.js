// Mic capture for the streaming voice client: downsample to 16 kHz mono, Int16, 100 ms frames.
// Each frame is posted to the main thread with the frame's RMS level (for the volume ring).
const RATE = 16000
const FRAME = 1600 // samples = 100 ms

class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.step = sampleRate / RATE // input samples per output sample (3 at 48 kHz, 2.756 at 44.1 kHz)
    this.phase = 0
    this.sum = 0
    this.count = 0
    this.frame = new Int16Array(FRAME)
    this.n = 0
    this.energy = 0
  }

  process(inputs) {
    const input = inputs[0][0]
    if (!input) return true
    for (let i = 0; i < input.length; i++) {
      // box-filter average of the input samples that fall into each 16 kHz sample (cheap anti-alias)
      this.sum += input[i]
      this.count++
      if (++this.phase < this.step) continue
      this.phase -= this.step
      const v = Math.max(-1, Math.min(1, this.sum / this.count))
      this.sum = 0
      this.count = 0
      this.energy += v * v
      this.frame[this.n++] = v < 0 ? v * 0x8000 : v * 0x7fff
      if (this.n === FRAME) {
        const pcm = this.frame.buffer
        this.port.postMessage({ pcm, rms: Math.sqrt(this.energy / FRAME) }, [pcm])
        this.frame = new Int16Array(FRAME)
        this.n = 0
        this.energy = 0
      }
    }
    return true
  }
}

registerProcessor('pcm-capture', PcmCapture)
