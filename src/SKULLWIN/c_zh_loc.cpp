#pragma pack(push, 8)
#include <algorithm>
#include <fstream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
#pragma pack(pop)

#include "c_zh_loc.h"
#include "c_gfx_main.h"
#include "c_gfx_pal.h"
#include "c_gfx_blit.h"
#include "c_gfx_str.h"
#include "c_rect.h"

namespace zh
{
  bool enabled = false;
  int scale = 2;

  namespace
  {
    const char* const root = "DATA/zh_cn/";

    struct Glyph
    {
      unsigned codepoint;
      ui16 rows[12];
    };

    struct Surface
    {
      int width;
      int height;
      std::vector<ui8> pixels;
      std::vector<ui8> mask;
      bool is_image = false;
      bool has_mask = false;

      Surface(int w, int h) : width(w), height(h), pixels(w * h * 4), mask(w * h * 4) {}

      bool contains(int x, int y) const
      {
        return x >= 0 && y >= 0 && x < width * 2 && y < height * 2;
      }

      int offset(int x, int y) const { return y * width * 2 + x; }
    };

    struct Image
    {
      int width = 0;
      int height = 0;
      int bpp = 0;
      bool doubled = false;
      std::vector<ui8> pixels;
      std::vector<ui8> mask;
    };

    std::vector<Glyph> font;
    std::unordered_map<unsigned, std::string> keyed;
    std::unordered_map<std::string, std::string> originals;
    std::unordered_map<unsigned, Image> images;
    bool have_image_directory = false;
    std::unordered_map<const void*, Surface> surfaces;
    Surface screen(ORIG_SWIDTH, ORIG_SHEIGHT);
    Surface frame(ORIG_SWIDTH, ORIG_SHEIGHT);
    SRWLOCK surface_lock = SRWLOCK_INIT;
    SRWLOCK frame_lock = SRWLOCK_INIT;

    struct Lock
    {
      Lock() { AcquireSRWLockExclusive(&surface_lock); }
      ~Lock() { ReleaseSRWLockExclusive(&surface_lock); }
    };

    unsigned key(int cat, int sub, int item)
    {
      return (cat & 255) << 16 | (sub & 255) << 8 | (item & 255);
    }

    unsigned le16(const ui8* bytes) { return bytes[0] | unsigned(bytes[1]) << 8; }
    unsigned le32(const ui8* bytes) { return le16(bytes) | le16(bytes + 2) << 16; }

    Image read_image(std::istream& file)
    {
      ui8 header[9];
      if (!file.read(reinterpret_cast<char*>(header), sizeof(header)))
        return {};
      Image patch;
      patch.doubled = memcmp(header, "ZHI2", 4) == 0;
      if (!patch.doubled && memcmp(header, "ZHI1", 4) != 0)
        return {};
      patch.width = le16(header + 4);
      patch.height = le16(header + 6);
      patch.bpp = header[8];
      if ((patch.bpp != 4 && patch.bpp != 8) || !patch.width || !patch.height)
        return {};

      const unsigned pitch = !patch.doubled && patch.bpp == 4 ? (patch.width + 1) / 2 : patch.width;
      const unsigned size = pitch * unsigned(patch.height);
      if (patch.doubled)
      {
        const int flags = file.get();
        if ((flags != 0 && flags != 1) || (patch.width & 1) || (patch.height & 1) || size > 4 * 65536)
          return {};
        if (flags == 1)
        {
          patch.mask.resize(size);
          if (!file.read(reinterpret_cast<char*>(patch.mask.data()), size) ||
              std::any_of(patch.mask.begin(), patch.mask.end(), [](ui8 v) { return v > 1; }))
            return {};
        }
      }
      else if (size > 65535)
        return {};

      patch.pixels.resize(size);
      if (!file.read(reinterpret_cast<char*>(patch.pixels.data()), size) || file.peek() != EOF ||
          (patch.doubled && patch.bpp == 4 &&
           std::any_of(patch.pixels.begin(), patch.pixels.end(), [](ui8 v) { return v > 15; })))
        return {};
      return patch;
    }

    bool read_font()
    {
      std::ifstream file(std::string(root) + "font12.bin", std::ios::binary);
      ui8 header[8];
      if (!file.read(reinterpret_cast<char*>(header), sizeof(header)) ||
          memcmp(header, "ZHF1", 4) != 0)
        return false;
      unsigned size = le32(header + 4);
      if (size == 0 || size > 0x110000)
        return false;
      std::vector<Glyph> loaded;
      loaded.reserve(size);
      for (unsigned i = 0; i < size; ++i)
      {
        ui8 record[28];
        if (!file.read(reinterpret_cast<char*>(record), sizeof(record)))
          return false;
        Glyph glyph = {};
        glyph.codepoint = le32(record);
        if (glyph.codepoint > 0x10ffff ||
            (!loaded.empty() && loaded.back().codepoint >= glyph.codepoint))
          return false;
        for (int y = 0; y < 12; ++y)
          glyph.rows[y] = le16(record + 4 + y * 2);
        loaded.push_back(glyph);
      }
      if (file.peek() != EOF)
        return false;
      font.swap(loaded);
      return true;
    }

    const Glyph* find_glyph(unsigned codepoint)
    {
      const auto it = std::lower_bound(font.begin(), font.end(), codepoint,
        [](const Glyph& glyph, unsigned code) { return glyph.codepoint < code; });
      return it != font.end() && it->codepoint == codepoint ? &*it : nullptr;
    }

    int hex_digit(char c)
    {
      if (c >= '0' && c <= '9')
        return c - '0';
      if (c >= 'A' && c <= 'F')
        return c - 'A' + 10;
      if (c >= 'a' && c <= 'f')
        return c - 'a' + 10;
      return -1;
    }

    bool parse_hex(const std::string& input, unsigned& result)
    {
      if (input.size() != 8 || input[2] != '/' || input[5] != '/')
        return false;
      result = 0;
      for (char c : input)
      {
        if (c == '/')
          continue;
        const int digit = hex_digit(c);
        if (digit < 0)
          return false;
        result = result * 16 + digit;
      }
      return true;
    }

    std::string unescape(const std::string& field)
    {
      std::string result;
      for (size_t i = 0; i < field.size(); ++i)
      {
        char c = field[i];
        if (c == '\\' && i + 1 < field.size())
        {
          switch (field[i + 1])
          {
            case 'n': c = '\n'; ++i; break;
            case 'r': c = '\r'; ++i; break;
            case 't': c = '\t'; ++i; break;
            case '\\': ++i; break;
            case 'x':
              if (i + 3 < field.size())
              {
                int high = hex_digit(field[i + 2]), low = hex_digit(field[i + 3]);
                if (high >= 0 && low >= 0)
                {
                  c = char(high * 16 + low);
                  i += 3;
                }
              }
              break;
          }
        }
        result += c;
      }
      return result;
    }

    bool valid_translation(const std::string& text)
    {
      if (text.empty() || text.size() >= text_capacity || text.find('\0') != std::string::npos)
        return false;
      const char* cursor = text.c_str();
      while (*cursor)
      {
        const char* previous = cursor;
        if (next(cursor) == 0xfffd && cursor == previous + 1)
          return false;
      }
      return true;
    }

    Surface* surface(const void* bitmap)
    {
      if (bitmap == gfxsys.dm2screen)
        return &screen;
      auto it = surfaces.find(bitmap);
      return it == surfaces.end() ? nullptr : &it->second;
    }

    Surface* make_surface(const void* bitmap, int width, int height)
    {
      if (bitmap == gfxsys.dm2screen)
        return &screen;
      if (width <= 0 || height <= 0 || width * height > 65536)
        return nullptr;
      Surface* result = surface(bitmap);
      if (result && result->width == width && result->height == height)
        return result;
      surfaces.erase(bitmap);
      return &surfaces.emplace(bitmap, Surface(width, height)).first->second;
    }

    void apply_image(c_pixel* bitmap, const Image& patch)
    {
      if (patch.pixels.empty())
        return;
      const auto* header = getbmpheader(BMPCAST(bitmap));
      const int factor = patch.doubled ? 2 : 1;
      if (header->width * factor != patch.width || header->height * factor != patch.height ||
          header->res != patch.bpp)
        return;
      if (!patch.doubled)
      {
        memcpy(bitmap, patch.pixels.data(), patch.pixels.size());
        return;
      }

      Lock lock;
      Surface* dest = make_surface(bitmap, header->width, header->height);
      if (dest)
      {
        dest->pixels = patch.pixels;
        dest->is_image = true;
        dest->has_mask = !patch.mask.empty();
        if (dest->has_mask)
          dest->mask = patch.mask;
        else
          std::fill(dest->mask.begin(), dest->mask.end(), 1);
      }
    }

    int pixel_at(const void* bitmap, int x, int y, int width, int bpp)
    {
      const auto* bytes = static_cast<const ui8*>(bitmap);
      if (bpp == BPP_8)
        return bytes[y * width + x];
      int byte = bytes[y * ((width + 1) / 2) + x / 2];
      return (x & 1) ? byte & 15 : byte >> 4;
    }

    void clear_rect(Surface& dest, const c_rect& rect, int step)
    {
      const int left = std::max(0, int(rect.x));
      const int right = std::min(dest.width, rect.x + rect.w);
      const int bottom = std::min(dest.height, rect.y + rect.h);
      if (left >= right)
        return;
      for (int y = std::max(0, int(rect.y)); y < bottom; ++y)
      {
        const int first = dest.offset(left * 2, y * 2);
        const int stride = dest.width * 2;
        if (step == 1)
        {
          memset(dest.mask.data() + first, 0, (right - left) * 2);
          memset(dest.mask.data() + first + stride, 0, (right - left) * 2);
        }
        else
          for (int x = left + ((left ^ y) & 1); x < right; x += 2)
          {
            int offset = dest.offset(x * 2, y * 2);
            dest.mask[offset] = dest.mask[offset + 1] = 0;
            dest.mask[offset + stride] = dest.mask[offset + stride + 1] = 0;
          }
      }
    }
  }

  void load(bool requested, bool automatic, FILE* log)
  {
    std::ifstream file(std::string(root) + "strings.tsv", std::ios::binary);
    enabled = requested || (automatic && file.is_open());
    if (!enabled)
      return;

    bool have_font = read_font();
    DWORD graphics = GetFileAttributesA("DATA/zh_cn/gfx");
    have_image_directory = graphics != INVALID_FILE_ATTRIBUTES &&
      (graphics & FILE_ATTRIBUTE_DIRECTORY) != 0;
    std::string line;
    unsigned rejected = 0;
    bool first = true;
    while (std::getline(file, line))
    {
      if (first && line.compare(0, 3, "\xef\xbb\xbf") == 0)
        line.erase(0, 3);
      first = false;
      if (!line.empty() && line.back() == '\r')
        line.pop_back();
      if (line.empty() || line[0] == '#' || line == "key\toriginal\ttranslation")
        continue;

      size_t a = line.find('\t');
      size_t b = a == std::string::npos ? a : line.find('\t', a + 1);
      if (b == std::string::npos || line.find('\t', b + 1) != std::string::npos)
      {
        ++rejected;
        continue;
      }
      const std::string id = line.substr(0, a);
      const std::string original = unescape(line.substr(a + 1, b - a - 1));
      const std::string translated = unescape(line.substr(b + 1));
      unsigned packed;
      if (!valid_translation(translated))
        ++rejected;
      else if (parse_hex(id, packed))
        keyed[packed] = translated;
      else if (id.empty() && !original.empty())
        originals[original] = translated;
      else
        ++rejected;
    }
    fprintf(log, "zh: font=%u keyed=%u originals=%u rejected=%u\n",
      unsigned(font.size()), unsigned(keyed.size()), unsigned(originals.size()), rejected);
    if (!have_font)
      fputs("zh: font12.bin missing or invalid, original text retained\n", log);
    fflush(log);
  }

  unsigned next(const char*& text)
  {
    unsigned lead = static_cast<ui8>(*text++);
    if (lead < 128)
      return lead;
    int length = lead >= 0xc2 && lead <= 0xdf ? 2 :
                 lead >= 0xe0 && lead <= 0xef ? 3 :
                 lead >= 0xf0 && lead <= 0xf4 ? 4 : 0;
    if (length == 0)
      return 0xfffd;
    unsigned code = lead & (127 >> length);
    for (int i = 0; i < length - 1; ++i)
    {
      unsigned byte = static_cast<ui8>(text[i]);
      if ((byte & 0xc0) != 0x80)
        return 0xfffd;
      code = (code << 6) | (byte & 63);
    }
    if ((length == 3 && code < 0x800) || (length == 4 && code < 0x10000) ||
        (code >= 0xd800 && code <= 0xdfff) || code > 0x10ffff)
      return 0xfffd;
    text += length - 1;
    return code;
  }

  int count(const char* text)
  {
    int length = 0;
    while (*text)
    {
      if (enabled)
        next(text);
      else
        ++text;
      ++length;
    }
    return length;
  }

  bool has_utf8(const char* text)
  {
    if (!enabled)
      return false;
    while (*text)
      if (next(text) >= 128)
        return true;
    return false;
  }

  void copy_text(char* dest, unsigned capacity, const char* text)
  {
    if (!capacity)
      return;
    const char* end = text;
    while (*end)
    {
      const char* following = end;
      if (enabled)
        next(following);
      else
        ++following;
      if (unsigned(following - text) >= capacity)
        break;
      end = following;
    }
    memmove(dest, text, end - text);
    dest[end - text] = 0;
  }

  const char* translation(const char* original, int cat, int sub, int item)
  {
    if (cat != -1)
    {
      auto it = keyed.find(key(cat, sub, item));
      if (it != keyed.end())
        return it->second.c_str();
    }
    auto it = originals.find(original);
    return it == originals.end() ? nullptr : it->second.c_str();
  }

  bool text_ready() { return enabled && !font.empty(); }

  void image(c_pixel* bitmap, int cat, int sub, int item)
  {
    if (!enabled || !have_image_directory || !bitmap)
      return;

    unsigned id = key(cat, sub, item);
    auto pair = images.emplace(id, Image());
    Image& patch = pair.first->second;
    if (pair.second)
    {
      char name[32];
      snprintf(name, sizeof(name), "gfx/%02X_%02X_%02X.zhimg", cat & 255, sub & 255, item & 255);
      std::ifstream file(std::string(root) + name, std::ios::binary);
      patch = read_image(file);
    }
    apply_image(bitmap, patch);
  }

  void reset()
  {
    Lock lock;
    surfaces.clear();
    std::fill(screen.mask.begin(), screen.mask.end(), 0);
  }

  ScreenUpdate::ScreenUpdate(const void* target) : locked(enabled && target == gfxsys.dm2screen)
  {
    if (locked)
      AcquireSRWLockExclusive(&frame_lock);
  }

  ScreenUpdate::~ScreenUpdate()
  {
    if (locked)
      ReleaseSRWLockExclusive(&frame_lock);
  }

  void forget(const void* bitmap)
  {
    if (enabled)
    {
      Lock lock;
      surfaces.erase(bitmap);
    }
  }

  void relocate(const void* old_bitmap, const void* new_bitmap)
  {
    if (!enabled || old_bitmap == new_bitmap)
      return;
    Lock lock;
    auto it = surfaces.find(old_bitmap);
    if (it != surfaces.end())
    {
      Surface moved = std::move(it->second);
      surfaces.erase(it);
      surfaces.erase(new_bitmap);
      surfaces.emplace(new_bitmap, std::move(moved));
    }
  }

  void glyph(c_pixel* bitmap, int width, int x, int y, unsigned codepoint,
             ui8 fg, ui8 bg, bool transparent)
  {
    const Glyph* shape = find_glyph(codepoint);
    if (!shape)
      shape = find_glyph(0xfffe);
    const int height = bitmap == gfxsys.dm2screen ? ORIG_SHEIGHT : getbmpheader(bitmap)->height;
    Lock lock;
    Surface* dest = make_surface(bitmap, width, height);
    if (!dest)
      return;
    for (int row = 0; row < 12; ++row)
      for (int col = 0; col < 12; ++col)
      {
        const bool ink = shape ? (shape->rows[row] & (0x8000 >> col)) != 0 :
          row == 0 || row == 11 || col == 0 || col == 11;
        if ((!ink && transparent) || !dest->contains(x * 2 + col, y * 2 + row))
          continue;
        int offset = dest->offset(x * 2 + col, y * 2 + row);
        dest->pixels[offset] = ink ? fg : bg;
        dest->mask[offset] = 1;
      }
  }

  void clear(const void* bitmap, const c_rect& rect, int step)
  {
    if (!enabled)
      return;
    Lock lock;
    if (Surface* dest = surface(bitmap))
      clear_rect(*dest, rect, step);
  }

  bool blit(const void* src, const void* dest, const c_rect& rect, int sx, int sy,
            int srcw, int destw, int alpha, int mode, int sbpp, int dbpp,
            const t_palette* palette)
  {
    if (!enabled || rect.w <= 0 || rect.h <= 0)
      return false;
    Lock lock;
    const Surface* from = surface(src);
    Surface* to = surface(dest);
    if (!from && !to)
      return false;
    if (!to && from)
      to = make_surface(dest, destw, getbmpheader(const_cast<t_bmp*>(static_cast<const t_bmp*>(dest)))->height);
    if (!to)
      return false;
    if (!from && alpha < 0)
    {
      clear_rect(*to, rect, 1);
      return false;
    }
    Surface saved(0, 0);
    if (from == to)
    {
      saved = *from;
      from = &saved;
    }
    const bool is_image = from && from->is_image;
    for (int y = 0; y < rect.h * 2; ++y)
      for (int x = 0; x < rect.w * 2; ++x)
      {
        int dx = rect.x * 2 + x, dy = rect.y * 2 + y;
        if (!to->contains(dx, dy))
          continue;
        int u = sx * 2 + ((mode & 1) ? rect.w * 2 - 1 - x : x);
        int v = sy * 2 + ((mode & 2) ? rect.h * 2 - 1 - y : y);
        int ar = from && from->contains(u, v) ? from->offset(u, v) : -1;
        int out = to->offset(dx, dy);
        const bool high = ar >= 0 && from->mask[ar];
        if (is_image && !high)
          continue;
        int color = high ? from->pixels[ar] : alpha < 0 ? 0 :
          pixel_at(src, u / 2, v / 2, srcw, sbpp);
        if (!is_image && alpha >= 0 && color == alpha)
          continue;
        if (high)
          to->pixels[out] = palette && dbpp == BPP_8 ? palettecolor_to_ui8(palette[color]) : color;
        to->mask[out] = high;
      }
    // A masked ZHI2 owns the transparency of all four subpixels. Blitting
    // the old sprite as well would overwrite the low-resolution background.
    return is_image && from->has_mask;
  }

  void stretch(const void* src, const void* dest, int width, int height, int dw, int dh)
  {
    if (!enabled)
      return;
    Lock lock;
    const Surface* from = surface(src);
    if (!from)
    {
      if (Surface* to = surface(dest))
      {
        std::fill(to->mask.begin(), to->mask.end(), 0);
        to->is_image = to->has_mask = false;
      }
      return;
    }
    if (from->width != width || from->height != height || src == dest)
      return;
    Surface* to = make_surface(dest, dw, dh);
    if (!to)
      return;
    to->is_image = from->is_image;
    to->has_mask = from->has_mask;
    for (int y = 0; y < dh * 2; ++y)
      for (int x = 0; x < dw * 2; ++x)
      {
        const int in = from->offset(x * width / dw, y * height / dh);
        const int out = to->offset(x, y);
        to->mask[out] = from->mask[in];
        to->pixels[out] = from->pixels[in];
      }
  }

  void scroll(const c_rect& rect, int dy)
  {
    if (!enabled || dy <= 0 || dy >= rect.h)
      return;
    Lock lock;
    const int start_x = std::max(0, int(rect.x)) * 2;
    const int end_x = std::min(ORIG_SWIDTH, rect.x + rect.w) * 2;
    const int end_y = std::min(ORIG_SHEIGHT, rect.y + rect.h) * 2;
    if (end_x <= start_x)
      return;
    for (int y = std::max(0, int(rect.y)) * 2; y + dy * 2 < end_y; ++y)
    {
      const int from = screen.offset(start_x, y + dy * 2);
      const int to = screen.offset(start_x, y);
      memmove(screen.pixels.data() + to, screen.pixels.data() + from, end_x - start_x);
      memmove(screen.mask.data() + to, screen.mask.data() + from, end_x - start_x);
    }
    c_rect exposed = rect;
    exposed.y += exposed.h - dy;
    exposed.h = dy;
    clear_rect(screen, exposed, 1);
  }

  void transition_line(const void* src, const void* dest, int source_offset, int dest_offset)
  {
    if (!enabled)
      return;
    Lock lock;
    const Surface* from = surface(src);
    Surface* to = surface(dest);
    if (!to)
      return;
    static const int columns[16] = {0, 1, 2, 2, 3, 4, 5, 6, 7, 7, 8, 9, 10, 11, 11, 12};
    for (int column = 0; column < 224; ++column)
    {
      const int out = dest_offset + column;
      const int in = source_offset + column / 16 * 13 + columns[column % 16];
      for (int y = 0; y < 2; ++y)
        for (int x = 0; x < 2; ++x)
        {
          int u = out % to->width * 2 + x, v = out / to->width * 2 + y;
          if (!to->contains(u, v))
            continue;
          const int target = to->offset(u, v);
          if (!from || in >= from->width * from->height)
            to->mask[target] = 0;
          else
          {
            const int source = from->offset(in % from->width * 2 + x, in / from->width * 2 + y);
            to->mask[target] = from->mask[source];
            to->pixels[target] = from->pixels[source];
          }
        }
    }
  }

  void snapshot()
  {
    if (!enabled)
      return;
    ScreenUpdate update(gfxsys.dm2screen);
    Lock lock;
    memcpy(gfxsys.dm2mscreen, gfxsys.dm2screen, ORIG_SWIDTH * ORIG_SHEIGHT);
    frame = screen;
  }

  void cursor(const void* src, const c_rect& rect, int sx, int sy, int width, int alpha)
  {
    if (!enabled)
      return;
    const int key = alpha & 0xff;
    for (int y = 0; y < rect.h; ++y)
      for (int x = 0; x < rect.w; ++x)
        if (pixel_at(src, sx + x, sy + y, width, BPP_8) != key)
        {
          int out = frame.offset((rect.x + x) * 2, (rect.y + y) * 2);
          frame.mask[out] = frame.mask[out + 1] = 0;
          frame.mask[out + screen_width] = frame.mask[out + screen_width + 1] = 0;
        }
  }

  const ui8* frame_pixels() { return frame.pixels.data(); }
  const ui8* frame_mask() { return frame.mask.data(); }

  bool selftest(FILE* log)
  {
    const auto verify = [log](bool pass, const char* step)
    {
      fprintf(log, "zh-selftest: %s %s\n", pass ? "PASS" : "FAIL", step);
      fflush(log);
      return pass;
    };
    bool ok = verify(text_ready() && find_glyph(0x4e2d) && find_glyph(0xff0c), "font loading");
    ok &= verify(translation("GAME PAUSED", 1, 0, 18) != nullptr &&
      translation("SNAKE STAFF\n\nADD 1 MANA \nBLOSSOM\n\nADD 1 STAFF") != nullptr,
      "keyed and exact-original lookup");
    if (!ok)
      return false;

    strdat.init();
    t_text sample[] = "\xe4\xb8\xad\xe6\x96\x87";
    i16 width = 0, height = 0, offset = 0;
    t_text line[text_capacity];
    ok &= verify(DM2_QUERY_STR_METRICS(sample, &width, &height) && width == 12 && height == 6 &&
      DM2_gfxstr_3929_04e2(sample, line, &offset, 6) == 6 && offset == 3 &&
      strlen(line) == 3, "UTF-8 metrics and wrapping");

    struct Bitmap
    {
      s_dm2bmpheader header;
      c_pixel pixels[12 * 12];
    } tile = {{BPP_8, 0, 12, 12}, {}};
    DM2_DRAW_STRING(tile.pixels, 12, 0, 5, 37, 0x4000, line);
    c_rect rect;
    rect.set(2, 2, 6, 6);
    blitter.blit(tile.pixels, gfxsys.dm2screen, &rect, 0, 0, 12, ORIG_SWIDTH,
      NOALPHA, BLITMODE0, BPP_8, BPP_8);
    snapshot();
    const auto* shape = find_glyph(0x4e2d);
    bool exact = true, has_detail = false;
    for (int y = 0; y < 12; ++y)
    {
      has_detail |= (shape->rows[y] & 0xaaa0) != ((shape->rows[y] & 0x5550) << 1);
      for (int x = 0; x < 12; ++x)
      {
        const int at = (4 + y) * screen_width + 4 + x;
        const bool ink = (shape->rows[y] & (0x8000 >> x)) != 0;
        exact &= frame_mask()[at] == ink && (!ink || frame_pixels()[at] == 37);
      }
    }
    ok &= verify(exact && has_detail, "12x12 indexed glyph through offscreen blit");

    struct IndexedTile
    {
      s_dm2bmpheader header;
      c_pixel pixels[4];
      ui8 palette[16];
    } indexed = {{BPP_4, 0, 3, 2}, {}, {99}};
    const char zhi1[] = "ZHI1\x03\x00\x02\x00\x04" "\x01\xf0\x34\x50";
    std::istringstream old_image(std::string(zhi1, sizeof(zhi1) - 1));
    apply_image(indexed.pixels, read_image(old_image));
    const ui8 expected[] = {0x01, 0xf0, 0x34, 0x50};
    ok &= verify(memcmp(indexed.pixels, expected, sizeof(expected)) == 0 &&
      indexed.palette[0] == 99, "4-bit zhimg override preserves the local palette");

    c_rect scroll_area;
    scroll_area.set(2, 1, 6, 7);
    scroll(scroll_area, 1);
    snapshot();
    bool scrolled = true;
    for (int y = 0; y < 12; ++y)
      for (int x = 0; x < 12; ++x)
        scrolled &= frame_mask()[(2 + y) * screen_width + 4 + x] ==
          ((shape->rows[y] & (0x8000 >> x)) != 0);
    ok &= verify(scrolled, "message scroll moves the overlay");

    c_pixel transparent[36] = {};
    c_rect sprite;
    sprite.set(2, 1, 6, 6);
    blitter.blit(transparent, gfxsys.dm2screen, &sprite, 0, 0, 6, ORIG_SWIDTH,
      0, BLITMODE0, BPP_8, BPP_8);
    snapshot();
    bool masked = true;
    for (int y = 0; y < 12; ++y)
      for (int x = 0; x < 12; ++x)
        masked &= frame_mask()[(2 + y) * screen_width + 4 + x] ==
          ((shape->rows[y] & (0x8000 >> x)) != 0);
    ok &= verify(masked, "transparent redraw preserves the overlay");

    blitter.fill(gfxsys.dm2screen, ui8_to_pixel(0), ORIG_SWIDTH, &scroll_area, BPP_8);
    snapshot();
    ok &= verify(std::none_of(frame.mask.begin(), frame.mask.end(), [](ui8 mask) { return mask != 0; }),
      "background fill clears the overlay");

    const char zhi2[] = "ZHI2\x04\x00\x02\x00\x04\x01"
      "\x01\x00\x00\x00\x00\x01\x00\x00"
      "\x0c\x03\x04\x04\x04\x0f\x04\x04";
    const std::string bytes(zhi2, sizeof(zhi2) - 1);
    std::istringstream masked_image(bytes);
    std::istringstream truncated(bytes.substr(0, bytes.size() - 1));
    const Image patch = read_image(masked_image);
    apply_image(indexed.pixels, patch);
    ok &= verify(!patch.pixels.empty() && read_image(truncated).pixels.empty() &&
      !surface(indexed.pixels), "ZHI2 decoding rejects truncated data and mismatched dimensions");

    IndexedTile source = {{BPP_4, 0, 2, 1}, {}, {}};
    IndexedTile moved = source;
    apply_image(source.pixels, patch);
    relocate(source.pixels, moved.pixels);
    t_palette palette[16] = {};
    ui8_to_palettecolor(&palette[12], 92);
    ui8_to_palettecolor(&palette[15], 95);
    glyph(tile.pixels, 12, 0, 0, 0x4e2d, 37, 38, false);
    const Surface before = *surface(tile.pixels);
    tile.pixels[1] = ui8_to_pixel(61);
    c_rect stamp;
    stamp.set(0, 0, 2, 1);
    // Leave the second low-resolution pixel without a high-resolution background.
    c_rect low_only;
    low_only.set(1, 0, 1, 1);
    clear(tile.pixels, low_only);
    blitter.blit(moved.pixels, tile.pixels, &stamp, 0, 0, 2, 12, 12, BLITMODE0, BPP_4, BPP_8, palette);
    blit_toscreen(tile.pixels, &stamp, 0, 0, 12, NOALPHA, BLITMODE0, BPP_8, BPP_8);
    snapshot();
    ok &= verify(!surface(source.pixels) && surface(moved.pixels) &&
      frame_mask()[0] && frame_pixels()[0] == 92 &&
      frame_mask()[screen_width + 1] && frame_pixels()[screen_width + 1] == 95 &&
      frame_mask()[1] && frame_pixels()[1] == before.pixels[1] &&
      frame_mask()[screen_width] && frame_pixels()[screen_width] == before.pixels[24] &&
      !frame_mask()[2] && pixel_at(gfxsys.dm2mscreen, 1, 0, ORIG_SWIDTH, BPP_8) == 61,
      "ZHI2 relocation, local palette mapping and transparent low/high backgrounds");
    forget(moved.pixels);
    ok &= verify(!surface(moved.pixels), "ZHI2 surface cleanup");
    forget(tile.pixels);
    return ok;
  }
}
