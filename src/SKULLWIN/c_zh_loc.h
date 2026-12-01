#ifndef C_ZH_LOC_H
#define C_ZH_LOC_H

#include <stdio.h>
#include "c_gfx_pixel.h"

class c_rect;

namespace zh
{
  constexpr unsigned text_capacity = 512;
  constexpr int screen_width = 640;
  constexpr int screen_height = 400;

  extern bool enabled;
  extern int scale;
  void load(bool requested, bool automatic, FILE* log);
  bool text_ready();
  unsigned next(const char*& text);
  int count(const char* text);
  bool has_utf8(const char* text);
  void copy_text(char* dest, unsigned capacity, const char* text);
  const char* translation(const char* original, int cat = -1, int sub = 0, int item = 0);
  void image(c_pixel* bitmap, int cat, int sub, int item);

  class ScreenUpdate
  {
    bool locked;
  public:
    explicit ScreenUpdate(const void* target);
    ~ScreenUpdate();
    ScreenUpdate(const ScreenUpdate&) = delete;
    ScreenUpdate& operator=(const ScreenUpdate&) = delete;
  };

  void reset();
  void forget(const void* bitmap);
  void relocate(const void* old_bitmap, const void* new_bitmap);
  void glyph(c_pixel* bitmap, int width, int x, int y, unsigned codepoint,
             ui8 fg, ui8 bg, bool transparent);
  void clear(const void* bitmap, const c_rect& rect, int step = 1);
  bool blit(const void* src, const void* dest, const c_rect& rect, int sx, int sy,
            int srcw, int destw, int alpha, int mode, int sbpp, int dbpp,
            const t_palette* palette);
  void stretch(const void* src, const void* dest, int width, int height, int dw, int dh);
  void transition_line(const void* src, const void* dest, int source_offset, int dest_offset);
  void scroll(const c_rect& rect, int dy);
  void snapshot();
  void cursor(const void* src, const c_rect& rect, int sx, int sy, int width, int alpha);
  const ui8* frame_pixels();
  const ui8* frame_mask();
  bool selftest(FILE* log);
}

#endif
