# 🔒 STRUKTUR VIDEO TERKUNCI — Keluarga Alba Ceria
## Referensi: Cocomelon Style
> Dokumen ini adalah STANDAR FINAL. Semua episode WAJIB ikuti struktur ini.

---

## 🎬 SUSUNAN VIDEO PER EPISODE (7 Menit)

```
┌─────────────────────────────────────────────────────┐
│  BAGIAN 1: INTRO (0:00 - 0:07)                      │
│  • Logo "Keluarga Alba Ceria" animasi bounce        │
│  • Jingle musik 7 detik                             │
│  • File: intro_final.mp4 (SAMA untuk semua episode) │
├─────────────────────────────────────────────────────┤
│  BAGIAN 2: OPENING EPISODE (0:07 - 0:30)            │
│  • Hook lucu 3 detik (Kimboy/Acha bikin ketawa)     │
│  • Alifah salam: "Hello friends! I'm Alifah!"      │
│  • Acha salam: "Hewwo! Me Acha! Hehehe!"           │
│  • Announce tema: "Today we learn about RED!"       │
├─────────────────────────────────────────────────────┤
│  BAGIAN 3: ISI EDUKASI (0:30 - 3:30)               │
│  • Scene 1: Perkenalan objek tema (60 detik)        │
│  • Scene 2: Eksplorasi/cerita (60 detik)            │
│  • Scene 3: Interaksi karakter + benda (60 detik)   │
│  • Scene 4: Build up ke lagu (30 detik)             │
├─────────────────────────────────────────────────────┤
│  BAGIAN 4: LAGU UTAMA (3:30 - 5:30)                │
│  • Lagu dinyanyikan FULL dengan musik               │
│  • Lirik muncul di layar (teks animasi)             │
│  • Karakter bergerak sesuai lirik                   │
│  • Chorus diulang 3x                               │
├─────────────────────────────────────────────────────┤
│  BAGIAN 5: REVIEW (5:30 - 6:30)                    │
│  • Recap pelajaran hari ini                         │
│  • Alifah tanya ke penonton (interaktif)            │
│  • Sound effect: ding ding untuk jawaban benar      │
├─────────────────────────────────────────────────────┤
│  BAGIAN 6: CLOSING (6:30 - 7:00)                   │
│  • Seluruh keluarga + Kimboy muncul                 │
│  • "Great job! See you next time!"                  │
│  • Ajakan subscribe + like animasi                  │
│  • Outro jingle (fade out)                          │
└─────────────────────────────────────────────────────┘
```

---

## 🎵 STRUKTUR AUDIO (TERKUNCI)

### Layer Audio yang WAJIB ada di setiap video:

```
Layer 1 — LAGU UTAMA (bukan TTS flat!)
  → Generate pakai: mureka/song-generator atau fal-ai/minimax-music/v2.5
  → Bukan voiceover biasa — harus ada MELODI dan NADA
  → Lirik sederhana, diulang 3x
  → Tempo: 100-120 BPM, ceria

Layer 2 — VOICEOVER DIALOG
  → Alifah: google/gemini-2.5-pro-preview-tts (childlike age 6)
  → Acha: google/gemini-2.5-pro-preview-tts (cadel bayi)
  → Ibu/Ayah: google/gemini-2.5-pro-preview-tts (warm/cheerful)
  → Hanya untuk dialog antar scene (bukan lagu)

Layer 3 — BACKGROUND MUSIC (BGM)
  → CassetteAI/music-generator
  → Volume: 30% (jangan tenggelam vokal)
  → Loop sepanjang video

Layer 4 — SOUND EFFECTS
  → elevenlabs/sound-effects
  → Setiap aksi karakter WAJIB ada sound
  → boing, pop, ding, splash, giggle, meow
```

### ❌ MASALAH EP001 yang diperbaiki:
- ❌ Lagu RED hanya TTS flat (orang bicara) → ✅ Harus ada melodi/nada seperti lagu
- ❌ VO tidak sync visual → ✅ Timing VO harus sesuai durasi scene
- ❌ Tidak ada intro → ✅ intro_final.mp4 dipasang di depan

---

## 🎬 STRUKTUR ANIMASI (TERKUNCI)

### Setiap scene WAJIB punya gerakan:

```
OPSI A — Kling Video (TERBAIK)
  → Generate video 5 detik per scene pakai Kling
  → Karakter benar-benar bergerak
  → Loop/extend ke durasi yang dibutuhkan
  → Paling mirip Cocomelon

OPSI B — Gambar + Efek Dinamis
  → Ken Burns zoom effect
  → Overlay animasi: bintang, confetti, teks bounce
  → Sound effect sync
  → Lebih cepat generate tapi kurang hidup
```

### Cocomelon Animation Rules:
- Karakter **selalu bergerak** — tidak pernah diam
- **Mulut sync** dengan voiceover (lip sync)  
- **Mata berkedip** setiap 3-4 detik
- **Tangan/tubuh bergoyang** saat lagu
- **Objek bounce masuk** dari luar frame
- **Teks lirik muncul** satu per satu sync lagu

---

## 📋 CHECKLIST PRODUKSI PER EPISODE

### Sebelum Render:
- [ ] Intro 7 detik terpasang di depan
- [ ] Hook lucu di detik 7-10
- [ ] Salam Alifah + Acha setelah hook
- [ ] Lagu utama punya MELODI (bukan TTS flat)
- [ ] Lirik lagu diulang 3x
- [ ] BGM sepanjang video (30% volume)
- [ ] Sound effect setiap aksi
- [ ] Review di menit 5:30
- [ ] Closing + subscribe di menit 6:30
- [ ] Outro fade out

### Setelah Render:
- [ ] Durasi tepat 7 menit
- [ ] Resolusi 1920x1080
- [ ] Audio tidak pecah/noise
- [ ] Intro ter-attach dengan benar
- [ ] Video bisa diplay smooth

---

## 🎵 TEMPLATE LIRIK LAGU (per episode)

### Format lirik yang catchy untuk anak:
```
[Verse]
[TEMA]! [TEMA]! What is [TEMA]?
[OBJEK 1] is [TEMA]!
[OBJEK 2] is [TEMA]!
[OBJEK 3] is [TEMA]!

[Chorus - diulang 3x]
[TEMA]! [TEMA]! Can you say [TEMA]?
[TEMA]! Very good! [TEMA]!
Yaaaay! [TEMA]! [TEMA]! [TEMA]!

[Outro]
Now we know [TEMA]!
So many [TEMA] things!
Great job everyone! Yaaaay!
```

### Contoh EP001 Red:
```
Red! Red! What is red?
Apple is red! Rose is red! Strawberry is red!
Red! Red! Can you say red?
RED! Very good! RED!
Yaaaay! Red! Red! Red!
```

---

## 🔧 ALUR PRODUKSI OTOMATIS (FINAL)

```
STEP 1: Generate LAGU dengan melodi
  → mureka/song-generator atau fal-ai/minimax-music/v2.5
  → Simpan: audio/EP00X/song_main.mp3

STEP 2: Generate VOICEOVER dialog per scene
  → google/gemini-2.5-pro-preview-tts
  → Simpan: audio/EP00X/scene_X_vo.mp3

STEP 3: Generate SOUND EFFECTS
  → elevenlabs/sound-effects
  → Simpan: audio/EP00X/sfx_X.mp3

STEP 4: Generate VIDEO CLIPS per scene
  → kling/v1.6/standard (5 detik, lalu extend)
  → Simpan: scene_clips/EP00X/scene_X.mp4

STEP 5: EXTEND clips ke durasi target
  → ffmpeg loop setiap clip ke durasi yang tepat

STEP 6: MERGE semua + PREPEND intro
  → ffmpeg concat: intro + semua scene
  → Mix audio: lagu + VO + BGM + SFX
  → Output: output_videos/EP00X_Title.mp4

STEP 7: VERIFY
  → Cek durasi = 7 menit
  → Cek audio sync
  → Upload ke YouTube
```

---

*Struktur Video Final v2.0 — Keluarga Alba Ceria*
*Terkunci: Maret 2026*
*Referensi: Cocomelon (Moonbug Entertainment)*
