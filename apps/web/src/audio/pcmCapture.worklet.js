// Runs on the audio thread: groups the input into stereo blocks and sends them to the page.
// 8192 is a multiple of the 128-frame render quantum, so every block is sent complete.
const BLOCK_FRAMES = 8192

class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super()
    this.filled = 0
    this.block = [new Float32Array(BLOCK_FRAMES), new Float32Array(BLOCK_FRAMES)]
  }

  process(inputs) {
    const input = inputs[0]
    if (input.length === 0) return true
    for (let channel = 0; channel < 2; channel++) {
      this.block[channel].set(input[channel] ?? input[0], this.filled)
    }
    this.filled += input[0].length
    if (this.filled >= BLOCK_FRAMES) {
      this.port.postMessage(this.block)
      this.block = [new Float32Array(BLOCK_FRAMES), new Float32Array(BLOCK_FRAMES)]
      this.filled = 0
    }
    return true
  }
}

registerProcessor('pcm-capture', PcmCaptureProcessor)
