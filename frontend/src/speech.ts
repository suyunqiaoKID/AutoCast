import type { Call } from "./stream"

export type SpeechOptions = {
  rate: number
  volume: number
  A: string
  B: string
}

export interface VoicePlayer {
  voices(): SpeechSynthesisVoice[]
  play(line: Call, options: SpeechOptions, onError: (reason: string)=>void): void
  stop(): void
}

// The server chooses the current line. Never let the browser build another backlog.
export class LocalSpeech implements VoicePlayer {
  private current = ""

  constructor(
    private readonly audio: SpeechSynthesis,
    private readonly create = (text:string) => new SpeechSynthesisUtterance(text)
  ) {}

  voices() {
    return this.audio.getVoices().filter(v=>v.localService && /^zh([-_]|$)/i.test(v.lang))
  }

  stop() {
    if (!this.current) return
    this.current = ""
    this.audio.cancel()
  }

  play(line: Call, options: SpeechOptions, onError: (reason:string)=>void) {
    if (this.current === line.id) return
    this.stop()
    const voices = this.voices()
    if (!voices.length) {
      onError("未找到本地中文语音，仍可使用字幕。")
      return
    }
    const utterance = this.create(line.text)
    const preferred = options[line.speaker]
    utterance.voice = voices.find(v=>v.voiceURI===preferred)
      ?? voices[line.speaker==="A"?0:1] ?? voices[0]
    utterance.lang = utterance.voice.lang
    utterance.volume = options.volume
    utterance.rate = options.rate * (line.speaker==="A"?1.2:1)
    utterance.onerror = () => {
      if (this.current===line.id) onError("系统朗读失败，请检查声库和音频输出。")
    }
    this.current = line.id
    this.audio.speak(utterance)
  }
}
