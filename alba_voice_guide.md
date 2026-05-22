# 🎙️ VOICE GUIDE — Keluarga Alba Ceria
> Standar suara resmi semua karakter. TERKUNCI — tidak boleh berubah.

---

## ✅ SUARA RESMI KARAKTER

| Karakter | Model | File Referensi | Karakteristik |
|----------|-------|---------------|---------------|
| **Kak Alifah** | `google/gemini-2.5-pro-preview-tts` | `alifah_gemini_v2.mp3` | Cheerful girl age 6, high pitched, energetic, excited |
| **Adik Acha** | `google/gemini-2.5-pro-preview-tts` | `acha_final.mp3` | Baby toddler age 2-3, cadel, babbling, giggly, tiny voice |
| **Ibu Putri** | `google/gemini-2.5-pro-preview-tts` | `ibu_putri_voice.mp3` | Warm gentle mother, soft and sweet, nurturing, calm |
| **Ayah Adam** | `google/gemini-2.5-pro-preview-tts` | `ayah_adam_voice.mp3` | Cheerful energetic father, playful, upbeat, funny |
| **Kimboy** | sound effects only | - | Cute cat meow sounds, no voice |

---

## 🎙️ PROMPT TEMPLATE PER KARAKTER

### Kak Alifah
```
-m "google/gemini-2.5-pro-preview-tts"
-r "Very young girl child age 6, high pitched childlike voice, bubbly and excited, energetic like kindergarten girl, sweet and cute, NOT adult, Cocomelon child character style"
```

### Adik Acha
```
-m "google/gemini-2.5-pro-preview-tts"
-r "Super cute baby toddler girl age 2-3, extremely tiny high pitched baby voice, cadel babbling in English, giggly and playful, mispronounces words like real toddler, pure innocent baby sound"
```
> Script Acha: selalu pakai kata cadel — "hewwo, pway, togeder, fwiends, yaaaay, hehehe, hihihi"

### Ibu Putri
```
-m "google/gemini-2.5-pro-preview-tts"
-r "Warm gentle loving mother voice, soft and sweet, calm and nurturing, young mother speaking to toddlers, smooth melodic tone, kind and reassuring, Cocomelon mom character style"
```

### Ayah Adam
```
-m "google/gemini-2.5-pro-preview-tts"
-r "Cheerful energetic young father voice, playful and fun, upbeat and enthusiastic, warm friendly dad, slightly goofy and funny, Cocomelon dad style, makes kids laugh and feel safe"
```

---

## 🔊 SOUND EFFECTS LIBRARY

Generate pakai: `elevenlabs/sound-effects`

| Sound | Prompt | Gunakan saat |
|-------|--------|-------------|
| Correct ⭐ | `cheerful ding bell correct answer children show` | Jawaban benar |
| Wrong ❌ | `funny toot buzzer wrong answer cartoon` | Jawaban salah |
| Pop 🎈 | `balloon pop cartoon fun` | Objek muncul |
| Boing 🐸 | `cartoon boing jump bounce fun kids` | Karakter melompat |
| Clap 👏 | `happy children clapping celebration` | Tepuk tangan |
| Giggle 😂 | `cute child giggling laughing` | Momen lucu |
| Meow 🐱 | `cute cartoon cat meow soft` | Kimboy muncul |
| Whoosh ✨ | `cartoon whoosh swipe transition kids` | Transisi scene |
| Magic ✨ | `magical sparkle twinkle children show` | Sesuatu ajaib muncul |
| Fanfare 🎺 | `short cheerful fanfare celebration kids` | Opening/closing |

---

## 🎵 BACKGROUND MUSIC

Model: `CassetteAI/music-generator`

```
Prompt: "Cheerful upbeat children's educational song background music, 
similar to Cocomelon style, bright and happy, simple melody, 
tempo 110 BPM, xylophone and glockenspiel, soft drums, 
child-friendly, loop-able, no vocals"
Duration: 30 seconds (loop)
```

---

## 📋 CHECKLIST AUDIO PER EPISODE

- [ ] Voiceover Alifah — opening & dialog
- [ ] Voiceover Acha — dialog cadel lucu
- [ ] Voiceover Ibu/Ayah — sesuai scene
- [ ] Lagu utama — diulang 3x
- [ ] Background music — sepanjang video
- [ ] Sound effects — setiap aksi karakter
- [ ] Volume mix: Voiceover 100% | BGM 35% | SFX 70%

---

*Voice Guide v1.0 — Keluarga Alba Ceria*
*Terkunci: Maret 2026*
