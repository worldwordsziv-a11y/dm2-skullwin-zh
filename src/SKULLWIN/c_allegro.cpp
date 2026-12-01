#include "c_zh_loc.h"
// FILE c_allegro.cpp

#include "dm2global.h" // ORIG_SHEIGHT, ORIG_SWIDTH
#include "startend.h" // THROW...
#include "c_sound.h"
#include "c_allegro.h"
#include <allegro5/allegro_windows.h>
#include <string>

c_allegro alg;

ALLEGRO_COLOR mypal[256];

namespace
{
  enum MenuDump { dump_disabled, dump_requested, dump_ready, dump_taken };
  volatile LONG menu_dump = dump_disabled;
  std::string frame_path, frame_temp_path;
}

void* thread_func(ALLEGRO_THREAD* thr, void* vparg);
#ifdef THIRDTHREAD
void* thread_func2(ALLEGRO_THREAD* thr, void* vparg);
#endif

void c_allegro::restart(void)
{
  dm2sound.stop_all_sound();
  al_stop_timer(al5_timer);
  al_flush_event_queue(al5_equeue);
//  al_clear_to_color(al_map_rgba(0, 0, 0, 255));
}

void c_allegro::start(void)
{
  if (!al_init()) exit(5);
  al_install_keyboard();
  al_install_mouse();

  al5_timer = al_create_timer(0.01); // 100 hz timer

  al5_equeue = al_create_event_queue();

  bool windowed = true; // HOT ALLEGRO_GETCONFIGINT("game","windowed",1) ? true : false;
  new_swidth = ORIG_SWIDTH * zh::scale;
  new_sheight = ORIG_SHEIGHT * zh::scale;
  new_colordepth = 32;

  int gfxflags = 0;
  if (windowed)
  {
    gfxflags |= ALLEGRO_WINDOWED;
  }
  else
    gfxflags |= ALLEGRO_FULLSCREEN; // _WINDOW;

  al_set_new_display_option(ALLEGRO_COLOR_SIZE, 32, ALLEGRO_REQUIRE);
  al_set_new_display_flags(gfxflags);
  al_set_new_display_refresh_rate(60);

  al5_display = al_create_display(new_swidth, new_sheight);
  if (al5_display == NULL)
    throw(THROW_DMABORT);
  if (zh::enabled)
    SetWindowTextW(al_get_win_window_handle(al5_display),
      L"\u5730\u4e0b\u57ce\u4e3b\uff12\uff1a\u9ab7\u9ac5\u5821\u4f20\u5947");

  if (!dm2sound.init()) throw(THROW_DMABORT);

  al_register_event_source(al5_equeue, al_get_keyboard_event_source());
#if 0 // see c_addon.cpp
  al_register_event_source(al5_equeue, al_get_mouse_event_source());
#endif
  al_register_event_source(al5_equeue, al_get_display_event_source(al5_display));
  al_register_event_source(al5_equeue, al_get_timer_event_source(al5_timer));

  al5_thread = al_create_thread(thread_func, NULL);
  if (al5_thread == NULL) exit(1);
  al_start_thread(al5_thread);

#ifdef THIRDTHREAD
  al5_thread2 = al_create_thread(thread_func2, NULL);
  if (al5_thread2 == NULL) exit(1);
  al_start_thread(al5_thread2);
#endif
}

void c_allegro::dtor(void)
{
  al_join_thread(al5_thread, NULL);
  al_destroy_thread(al5_thread);

  if (al5_timer)
  {
    al_destroy_timer(al5_timer);
    al5_timer = NULL;
  }
  if (al5_equeue)
  {
    al_destroy_event_queue(al5_equeue);
    al5_equeue = NULL;
  }
  if (al5_display)
  {
    al_destroy_display(al5_display);
    al5_display = NULL;
  }
}

void c_allegro::set_mouse(i16 x, i16 y)
{
  al_set_mouse_xy(al5_display, x * zh::scale, y * zh::scale);
}

void c_allegro::vsync(void)
{
//  al_wait_for_vsync();
}

void c_allegro::enable_menu_dump()
{
  InterlockedExchange(&menu_dump, dump_requested);
}

void c_allegro::menu_drawn()
{
  InterlockedCompareExchange(&menu_dump, dump_ready, dump_requested);
}

bool c_allegro::take_menu_dump()
{
  return InterlockedCompareExchange(&menu_dump, dump_taken, dump_ready) == dump_ready;
}

void c_allegro::enable_frame_dump(const char* directory)
{
  frame_path = std::string(directory) + "/frame.ppm";
  frame_temp_path = frame_path + ".tmp";
  frame_dump_enabled = true;
}

void c_allegro::stretchblit(i8* bptr, bool dump_menu)
{
  while (al_is_d3d_device_lost(al5_display));

  ALLEGRO_LOCKED_REGION* ar = al_lock_bitmap(al_get_backbuffer(al5_display),
    ALLEGRO_PIXEL_FORMAT_ARGB_8888, ALLEGRO_LOCK_WRITEONLY);
  if (ar == NULL)
    throw(THROW_DMABORT);

  const ui8* pixels = zh::frame_pixels();
  const ui8* mask = zh::frame_mask();
  ui32 colors[256];
  for (int i = 0; i < 256; ++i)
    colors[i] = 0xff000000u | (ui32(mypal[i].r) << 16) |
      (ui32(mypal[i].g) << 8) | ui32(mypal[i].b);
  int high_x[ORIG_SWIDTH * 3];
  for (int x = 0; x < new_swidth; ++x)
    high_x[x] = x * 2 / zh::scale;
  const bool dump_frame = frame_dump_pending;
  frame_dump_pending = false;
  FILE* dump = dump_frame ? fopen(frame_temp_path.c_str(), "wb")
                          : dump_menu ? fopen("menu-frame.ppm", "wb") : nullptr;
  bool dump_ok = true;
  if (dump)
    dump_ok = fprintf(dump, "P6\n%d %d\n255\n", new_swidth, new_sheight) >= 0;
  for (int y = 0; y < new_sheight; ++y)
  {
    auto* dest = reinterpret_cast<ui32*>(static_cast<ui8*>(ar->data) + y * ar->pitch);
    const int high_y = y * 2 / zh::scale;
    const i8* low = bptr + (high_y / 2) * ORIG_SWIDTH;
    for (int x = 0; x < new_swidth; ++x)
    {
      int high = high_y * zh::screen_width + high_x[x];
      ui8 index = zh::enabled && mask[high] ? pixels[high] : static_cast<ui8>(low[high_x[x] / 2]);
      dest[x] = colors[index];
    }
    if (dump)
    {
      ui8 rgb[ORIG_SWIDTH * 3 * 3];
      for (int x = 0; x < new_swidth; ++x)
      {
        rgb[x * 3] = ui8(dest[x] >> 16);
        rgb[x * 3 + 1] = ui8(dest[x] >> 8);
        rgb[x * 3 + 2] = ui8(dest[x]);
      }
      dump_ok = fwrite(rgb, 3, new_swidth, dump) == size_t(new_swidth) && dump_ok;
    }
  }

  al_unlock_bitmap(al_get_backbuffer(al5_display));
  al_flip_display();
  if (dump)
  {
    dump_ok = fclose(dump) == 0 && dump_ok;
    if (dump_frame)
    {
      if (dump_ok)
        dump_ok = MoveFileExA(frame_temp_path.c_str(), frame_path.c_str(), MOVEFILE_REPLACE_EXISTING) != 0;
      if (!dump_ok)
        remove(frame_temp_path.c_str());
    }
  }
  if (dump_frame && (!dump || !dump_ok))
    fprintf(stderr, "Could not write frame capture to %s\n", frame_path.c_str());
}

void c_allegro::start_timer(void)
{
  al_start_timer(al5_timer);
}

void c_allegro::stop_timer(void)
{
  al_stop_timer(al5_timer);
}

void c_allegro::hide_mouse(void)
{
  al_hide_mouse_cursor(al5_display);
}
