#pragma pack(push, 8)
#include <string>
#pragma pack(pop)
#include "c_zh_loc.h"
#include "c_gfx_str.h"
#include "util.h"
#include "c_xrect.h"
#include "c_querydb.h"
#include "c_dballoc.h"
#include "c_str.h"
#include "c_gfx_blit.h"
#include "c_gfx_pal.h"
#include "c_gfx_main.h"
#include "c_hero.h"
#include "c_tmouse.h"
#include "dm2data.h"

c_stringdata strdat;

#ifdef NOTIFY
t_text notify[320/8+1]; // TODO temporary
#endif

void c_stringdata::init(void)
{
  i16 i = 0;
  for (i = 0; i < 5; i++)
    fnum[i] = '\0'; // in c_str.cpp

  for (i = 0; i < 24; i++)
    font[i] = c_pixel(E_COL00);

  strx = 0;
  stry = 0;
  strxplus = 7;
  strptr = NULL;
  gfxstrw1 = 6;
  gfxstrw2 = 1;
  gfxstrw3 = 1;
  gfxstrw4 = 6;
}

static c_pixel* DM2_QUERY_FONT(ui8 eaxb, i8 edxb, i8 ebxb)
{
  i16 k = 0;
  for (i16 i=0; i < 6; i++)
  {
    i8 byterg11 = strdat.strptr[(i << 7) + eaxb];

    for (i16 j=0; j < 3; j++)
    {
      ui8 ubyterg12;
      if ((byterg11 & 0x10) == 0)
        ubyterg12 = ebxb << 4;
      else
        ubyterg12 = edxb << 4;
      if ((byterg11 & 0x8) == 0)
        ubyterg12 |= ebxb;
      else
        ubyterg12 |= edxb;
      byterg11 *= 4;
      strdat.font[k++] = ui8_to_pixel(ubyterg12);
    }
  }
  return strdat.font;
}

bool DM2_QUERY_STR_METRICS(t_text* text, i16* edxpw, i16* ebxpw)
{
  if (text == NULL)
    return false;
  const bool full_cell = zh::has_utf8(text);
  int wordrg2 = zh::count(text) * strdat.gfxstrw4 - (full_cell ? 0 : strdat.gfxstrw2);
  i16 wordrg6 = strdat.gfxstrw1 - (full_cell ? 0 : strdat.gfxstrw3);
  if (wordrg2 <= 0)
    return false;
  *edxpw = wordrg2 > 32767 ? 32767 : wordrg2;
  *ebxpw = wordrg6;
  return true;
}

// stacksize was 0x2c
void DM2_DRAW_STRING(c_pixel* destgfx, i16 edxw, i16 ebxw, i16 ecxw, i16 argw0, i16 argw1, t_text* argpt2)
{
  const ui8 fg = mkub(argw0);
  const ui8 bg = mkub(argw1);
  const bool transparent = (argw1 & 0x4000) != 0;
  t_palette palette[PAL16];
  c_rect rc_10;
  i16 vw_18;
  i16 vw_1c;
  const int dest_height = destgfx == gfxsys.dm2screen ? ORIG_SHEIGHT :
    (zh::enabled ? getbmpheader(destgfx)->height : 0);
  const t_resolution dbpp = zh::enabled && destgfx != gfxsys.dm2screen ?
    getbmpheader(destgfx)->res : BPP_8;

  vw_1c = edxw;
  if (*argpt2 != '\0')
  {
    if ((argw1 & wcon(0x4000)) == wcon(0x0))
      vw_18 = -1;
    else
    {
      argw1 &= lcon(0xffffbfff);
      vw_18 = argw1;
    }
    rc_10.x = ebxw;
    if (dbpp == BPP_8)
    {
      ui8_to_palettecolor(&palette[E_COL00], mkub(argw0));
      ui8_to_palettecolor(&palette[E_COL01], mkub(argw1));
      argw0 = 0;
      argw1 = 1;
      if (vw_18 != lcon(0xffffffff))
        vw_18 = 1;
    }
    rc_10.h = strdat.gfxstrw1;
    ecxw += strdat.gfxstrw3 - (rc_10.h - 1);
    rc_10.y = ecxw;
    rc_10.w = strdat.gfxstrw4;
    const char* text = argpt2;
    do
    {
      unsigned code = zh::enabled ? zh::next(text) : static_cast<ui8>(*text++);
      ui16 destw;
      if (destgfx == gfxsys.dm2screen)
        destw = ORIG_SWIDTH;
      else
        destw = vw_1c;

      if (zh::enabled && code >= 128)
        zh::glyph(destgfx, destw, rc_10.x, rc_10.y - strdat.gfxstrw3, code, fg, bg, transparent);
      else
      {
        c_rect visible = rc_10;
        int sx = 0, sy = 0;
        if (zh::enabled)
        {
          if (visible.x < 0)
          {
            sx = -visible.x;
            visible.w -= sx;
            visible.x = 0;
          }
          if (visible.y < 0)
          {
            sy = -visible.y;
            visible.h -= sy;
            visible.y = 0;
          }
          if (visible.x + visible.w > destw)
            visible.w = destw - visible.x;
          if (visible.y + visible.h > dest_height)
            visible.h = dest_height - visible.y;
        }
        if (visible.w > 0 && visible.h > 0)
          blitter.blit(DM2_QUERY_FONT(code < 128 ? code : '?', CUTX8(argw0), CUTX8(argw1)),
            destgfx, &visible, sx, sy, 6, destw, vw_18, BLITMODE0, BPP_4, dbpp,
            dbpp == BPP_8 ? palette : NULL);
      }

      rc_10.x += strdat.gfxstrw4;
    } while (*text != '\0');
  }
}

// stacksize was 0x2c
void DM2_DRAW_STRONG_TEXT(c_pixel* destgfx, i16 edxw, i16 ebxw, i16 ecxw, i16 argw0, i16 argw1, t_text* argpt2)
{
  i16 vw_08;
  i16 vw_0c;

  if (DM2_QUERY_STR_METRICS(argpt2, &vw_0c, &vw_08))
  {
    if (!(argw1 & 0x4000))
    {
      c_rect area;
      area.set(ebxw - 1, ecxw - vw_08, vw_0c + 2, vw_08 + 2);
      ui16 pixels;
      if (destgfx == gfxsys.dm2screen)
        pixels = ORIG_SWIDTH;
      else
        pixels = edxw;
      if (zh::enabled)
      {
        c_rect bounds;
        bounds.set_origin(pixels, destgfx == gfxsys.dm2screen ? ORIG_SHEIGHT : getbmpheader(destgfx)->height);
        i16 dx, dy;
        area.unify(&bounds, OO dx, OO dy);
      }
      if (area.w > 0 && area.h > 0)
        blitter.fill(destgfx, ui8_to_pixel(CUTUX8(argw1)), pixels, &area, BPP_8);
    }
    DM2_DRAW_STRING(destgfx, edxw, ebxw, ecxw + 1, unsignedword(palettecolor_to_ui8(paldat.palette[E_COL00])), unsignedword(palettecolor_to_ui8(paldat.palette[15])) | uwcon(0x4000), argpt2);
    DM2_DRAW_STRING(destgfx, edxw, ebxw + 1, ecxw + 1, unsignedword(palettecolor_to_ui8(paldat.palette[E_COL00])), unsignedword(palettecolor_to_ui8(paldat.palette[15])) | uwcon(0x4000), argpt2);
    DM2_DRAW_STRING(destgfx, edxw, ebxw, ecxw, argw0, argw1 | wcon(0x4000), argpt2);
  }
}

static bool button_text_rect(c_rect& rect, c_rect& bounds, i16 query, t_text*& text, t_text* clipped,
                             bool shadow)
{
  i16 width, height;
  if (!DM2_QUERY_STR_METRICS(text, &width, &height))
    return false;
  if (!zh::has_utf8(text))
    return DM2_QUERY_BLIT_RECT(NULL, &rect, query, IO width, IO height) != NULL;

  const int padding = shadow ? 1 : 0;
  i16 source_x = width + padding, source_y = height + padding;
  if (!DM2_QUERY_BLIT_RECT(NULL, &rect, query, IO source_x, IO source_y) ||
      !rect.unify(&bounds, OO source_x, OO source_y) ||
      rect.h < height + padding)
    return false;
  if (rect.w >= width + padding)
    return true;

  const char* end = text;
  const int cells = (rect.w - padding) / strdat.gfxstrw4;
  for (int cell = 0; cell < cells && *end; ++cell)
    zh::next(end);
  if (end == text)
    return false;
  const unsigned bytes = unsigned(end - text) + 1;
  zh::copy_text(clipped, bytes < zh::text_capacity ? bytes : zh::text_capacity, text);
  text = clipped;
  DM2_QUERY_STR_METRICS(text, &width, &height);
  source_x = width + padding;
  source_y = height + padding;
  return DM2_QUERY_BLIT_RECT(NULL, &rect, query, IO source_x, IO source_y) &&
    rect.unify(&bounds, OO source_x, OO source_y) && rect.w >= width + padding &&
    rect.h >= height + padding;
}

// stacklen was 0x24
// old name: DM2_DRAW_SIMPLE_STR, TODO: tell SPX new name
void DM2_DRAW_BUTTON_STR(c_buttongroup* buttongroup, i16 edxw, i16 ebxw, i16 ecxw, t_text* argpt0)
{
  c_rect rc_00;
  t_text clipped[zh::text_capacity];
  i16 vw_0c;
  i16 vw_10;

  vw_10 = ebxw;
  vw_0c = ecxw;
  if (button_text_rect(rc_00, buttongroup->button.r, edxw, argpt0, clipped, false))
  {
    DM2_DRAW_STRING(PIXELCAST(dm2_dballochandler.DM2_GET_BMP(buttongroup->button.dbidx)), buttongroup->button.r.w, rc_00.x - buttongroup->button.r.x, rc_00.y + rc_00.h - 1 - buttongroup->button.r.y, vw_10, vw_0c, argpt0);
    DM2_ADJUST_BUTTONGROUP_RECTS(buttongroup, &rc_00);
  }
}

// stacklen was 0x24
void DM2_DRAW_NAME_STR(c_buttongroup* buttongroup, i16 edxw, i16 ebxw, i16 ecxw, t_text* argpt0)
{
  c_rect rc_00;
  t_text clipped[zh::text_capacity];

  i16 vw_10 = ebxw;
  i16 vw_0c = ecxw;
  const bool full_cell = argpt0 && zh::has_utf8(argpt0);
  if (button_text_rect(rc_00, buttongroup->button.r, edxw, argpt0, clipped, true))
  {
    DM2_DRAW_STRONG_TEXT(PIXELCAST(dm2_dballochandler.DM2_GET_BMP(buttongroup->button.dbidx)), buttongroup->button.r.w, rc_00.x - buttongroup->button.r.x, rc_00.y + rc_00.h - (full_cell ? 2 : 1) - buttongroup->button.r.y, vw_10, vw_0c, argpt0);
    DM2_ADJUST_BUTTONGROUP_RECTS(buttongroup, &rc_00);
  }
}

void DM2_DRAW_VP_STR(i16 eaxw, i16 edxw, i16 ebxw, t_text* ecxtp)
{
  DM2_DRAW_STRING(PIXELCAST(gfxsys.bitmapptr), getbmpheader(gfxsys.bitmapptr)->width, eaxw, edxw, ebxw, unsignedword(palettecolor_to_ui8(paldat.palette[12])) | uwcon(0x4000), ecxtp);
}

void DM2_DRAW_GUIDED_STR(t_text* eaxtp)
{
  if (*eaxtp == '\f')
  {
    ++eaxtp;
    DM2_QUERY_TOPLEFT_OF_RECT(0x22c, OO strdat.stry, OO strdat.strx);
  }
  i16 offset = 0;
  t_text line[zh::text_capacity];
  while (eaxtp[offset])
  {
    DM2_gfxstr_3929_04e2(eaxtp, line, &offset, 18 * strdat.gfxstrw4);
    DM2_DRAW_VP_STR(strdat.stry, strdat.strx,
      palettecolor_to_ui8(paldat.palette[13]), line);
    strdat.strx += strdat.strxplus;
    if (eaxtp[offset] == '\n')
      ++offset;
  }
}

void DM2_PRINT_SYSERR_TEXT(i16 eaxw, i16 edxw, i16 ebxw, i16 ecxw, t_text* argpt0)
{
  DM2_DRAW_STRING(gfxsys.dm2screen, ORIG_SWIDTH, eaxw, edxw, ebxw, ecxw, argpt0);
}

void DM2_DRAW_VP_RC_STR(i16 eaxw, i16 edxw, t_text* ebxtp)
{
  c_rect rc_00;
  i16 vw_08;
  i16 vw_0c;

  if (DM2_QUERY_STR_METRICS(ebxtp, &vw_08, &vw_0c))
    if (DM2_QUERY_BLIT_RECT(NULL, &rc_00, eaxw, IO vw_08, IO vw_0c) != NULL)
      DM2_DRAW_VP_STR(rc_00.x, rc_00.y + rc_00.h - 1, edxw, ebxtp);
}

void DM2_DRAW_LOCAL_TEXT(i32 eaxl, i32 edxl, i16 ebxw, t_text* ecxtp)
{
  c_ql32 vql_00;
  c_ql32 vql_04;
  c_rect rc_08;
  i16 vw_10;
  i16 vw_14;

  vql_04.poke32(eaxl);
  vql_00.poke32(edxl);
  if (DM2_QUERY_STR_METRICS(ecxtp, &vw_10, &vw_14))
    if (DM2_QUERY_BLIT_RECT(NULL, &rc_08, vql_04.peek16(), IO vw_10, IO vw_14) != NULL)
      DM2_DRAW_STRONG_TEXT(PIXELCAST(gfxsys.bitmapptr), getbmpheader(gfxsys.bitmapptr)->width, rc_08.x, rc_08.y + rc_08.h - 1, vql_00.peek16(), ebxw, ecxtp);
}

//#######################################
// Attention: those two call each other!
//#######################################

#include "c_alloc.h"
#include "c_gdatfile.h"
#include "startend.h"

// TODO: optimize temporaries
#include "regs.h"
#include "emu.h"

static std::string gdat_text(i8 cat, i8 sub, i8 item, bool localize, unsigned depth);

static std::string format_skstr(const t_text* eaxtp, unsigned depth, bool localize)
{
  c_nreg _RG1;
  c_nreg _RG2;
  std::string output;
  const t_text* RG5t = eaxtp;
  t_text* RG6t;
  t_text tarr_80[zh::text_capacity] = {};
  t_text tarr_104[3]; // dim was 4, but 3 seems to be enough
  tarr_104[2] = '\0'; // added: go safe, there's a strcpy
  i8 opt51;
  i8 opt52;
  i8 opt53;
  i32 opt6;

  if (depth >= 8)
    return output;

  //m_2A79E:
  for (;;)
  {
    i8 c;
    for (;;)
    {
      c = *RG5t;
      if (c == '\0')
      {
        //m_2A9C2:
        return output;
      }
      if (c == '.' && RG5t[1] == 'Z' && strspn(RG5t + 2, "0123456789") >= 3)
        break;
      //m_2A7BB:
      if (c == 1 && RG5t[1])
        break;
      //m_2A9B9:
      output += c;
      if (output.size() >= zh::text_capacity * 4)
        return output;
      RG5t++;
    }

    //m_2A7C8:
    if (c != 1)
    {
      //m_2A7DF:
      RG2L = 0;
      RG5t += 2;
      //m_2A7F6:
      for (i16 i=0; i<3; i++)
      {
        //m_2A7E8:
        i32 RG3l = unsignedlong(*RG5t++);
        RG2L = RG2L * lcon(0xa) + RG3l - lcon(0x30);
      }
    }
    else
    {
      RG5t += unsignedlong(c);
      RG2L = unsignedlong(*RG5t);
      RG2L -= lcon(0x20);
      RG5t += unsignedlong(c);
    }
    //m_2A7FE:
    tarr_80[0] = 0;
    RG6t = tarr_80;
    opt53 = 1;

    int option = -1; // range -1...6
    if (RG2UW > mkuw(lcon(0x1c)))
      option = 0;
    else
    {
      RG1L = unsignedlong(RG2W);
      switch (RG1L)
      {
        case 0:
          //m_2A821:
          opt6 = unsignedlong(ddat.v1e0218);
          option = 6;
          break;

        case 1:
          //m_2A82B:
          opt6 = (-ddat.v1d70c5 + lcon(0x3ff)) >> bcon(0xa);
          option = 6;
          break;

        case 2:
          //m_2A873:
          opt51 = -2;
          opt52 = RG1Bhi ^ RG2Bhi;
          option = 5;
          break;

        case 3:
          option = 4;
          break;

        case 4:
          option = 3;
          break;

        case 5:
        case 6:
        case 16:
        case 18:
        case 19:
        case 21:
          option = 0;
          break;

        case 7:
          //m_2A8AA:
          if (ddat.v1e098c != -1)
            RG6t = const_cast<t_text*>(zh::translation(party.hero[ddat.v1e098c].name1));
          break;

        case 8:
          //m_2A901:
          RG6t = ddat.v1d1542;
          break;

        case 9:
          //m_2A90C:
          RG6t = ddat.v1d1546;
          break;

        case 10:
          //m_2A843:
          opt6 = signedlong(ddat.v1e099a);
          option = 6;
          break;

        case 11:
          //m_2A84A:
          opt6 = signedlong(ddat.v1e098e);
          option = 6;
          break;

        case 12:
          //m_2A851:
          opt6 = signedlong(ddat.v1e0998);
          option = 6;
          break;

        case 13:
          //m_2A858:
          opt6 = signedlong(ddat.v1e0996);
          option = 6;
          break;

        case 14:
          //m_2A85F:
          opt6 = signedlong(ddat.v1e098a);
          option = 6;
          break;

        case 15: // ddat.v1e0992 == 1 can't be anymore! TODO option 4 still needed?
          //m_2A8D4:
          if (ddat.v1e0992 == 2)
            option = 3;
          break;

        case 17:
          //m_2A879:
          opt53 = 7;
          opt51 = RG1Blo ^ RG2Blo;
          opt52 = CUTX8(ddat.v1e0994);
          option = 5;
          break;

        case 20:
          option = 2;
          break;

        case 22: // some code removed, ddat.v1d154e always 1
          //m_2A93C:
          RG6t = ddat.datafoldername;
          break;

        case 23:
          //m_2A955:
          tarr_104[0] = ddat.v1e099c;
          tarr_104[1] = RG1Bhi ^ RG2Bhi;
          DM2_STRCPY(tarr_80, tarr_104);
          break;

        case 24:
          //m_2A97F:
          RG6t = table1d674e[signedlong(ddat.v1d674c)];
          break;

        case 25:
          //m_2A83C:
          opt6 = signedlong(ddat.v1d70c9);
          option = 6;
          break;

        case 26:
          option = 1;
          break;

        case 27:
          //m_2A933:
          opt51 = -2;
          opt52 = 6;
          option = 5;
          break;

        case 28:
          //m_2A917:
          if (gdat.filetype2)
            option = 1;
          else
            option = 2;
          break;

        default: throw(THROW_DMABORT);
      }
    }

    switch (option)
    {
      case 0:
        //m_2A991:
        RG6t = v1d10f4;
        break;

      case 1:
        //m_2A92B:
        RG6t = ddat.v1d676a;
        break;

      case 2:
        //m_2A920:
        RG6t = ddat.v1d675a;
        break;

      case 3:
        //m_2A8F6:
        RG6t = ddat.v1d153e;
        break;

      case 4:
        //m_2A8EB:
        RG6t = ddat.v1d153a;
        break;

      case 5:
        //m_2A883:
        zh::copy_text(RG6t, sizeof(tarr_80), gdat_text(opt53, opt51, opt52, localize, depth + 1).c_str());
        break;

      case 6:
        //m_2A867:
        DM2_LTOA10(opt6, RG6t);
        break;
    }

    //m_2A996:
    output += option == 5 ? RG6t : format_skstr(RG6t, depth + 1, localize);
    if (output.size() >= zh::text_capacity * 4)
      return output;
  }
  FOREND
}

t_text* DM2_FORMAT_SKSTR(const t_text* text, t_text* dest, unsigned capacity, bool localize)
{
  if (dest == NULL)
  {
    localize = false;
    dest = UPCAST(t_text, ddat.vp_1e097c[ddat.v1e0988]);
    ddat.v1e0988 = (ddat.v1e0988 + 1) % 2;
    capacity = 128;
  }
  zh::copy_text(dest, capacity, format_skstr(text, 0, localize).c_str());
  return dest;
}

static std::string gdat_text(i8 cat, i8 sub, i8 item, bool localize, unsigned depth)
{
  const auto* raw = UPCAST(t_text, DM2_QUERY_GDAT_ENTRY_DATA_BUFF(cat, sub, 5, item));
  if (!raw || depth >= 8)
    return {};
  const unsigned length = DM2_QUERY_GDAT_ENTRY_DATA_LENGTH(cat, sub, 5, item);
  std::string decoded(raw, length);
  if (ddat.v1e0984)
    for (unsigned i = 0; i < length; ++i)
      decoded[i] = char(~static_cast<ui8>(decoded[i]) - i);
  decoded.resize(strlen(decoded.c_str()));

  if (localize && zh::text_ready())
  {
    const size_t suffix = decoded.find(":CM");
    const char* translated = zh::translation(decoded.c_str(), mkub(cat), mkub(sub), mkub(item));
    if (!translated && suffix != std::string::npos)
      translated = zh::translation(decoded.substr(0, suffix).c_str());
    if (translated)
    {
      if (suffix == std::string::npos)
        return format_skstr(translated, depth, true);
      std::string name = translated;
      const auto colon = name.find(':');
      if (colon != std::string::npos)
        name.resize(colon);
      return format_skstr(name.c_str(), depth, true) + decoded.substr(suffix);
    }
  }
  return format_skstr(decoded.c_str(), depth, localize);
}

t_text* DM2_QUERY_GDAT_TEXT(i8 cat, i8 sub, i8 item, t_text* dest, unsigned capacity, bool localize)
{
  auto result = gdat_text(cat, sub, item, localize, 0);
  if (localize && result.size() >= capacity && result.find(":CM") != std::string::npos)
    result = gdat_text(cat, sub, item, false, 0);
  zh::copy_text(dest, capacity, result.c_str());
  return dest;
}

void DM2_DRAW_TEXT_TO_BACKBUFF(i32 eaxl, i32 edxl, t_text* ebxtp)
{
  c_nreg _RG1; RG1L = eaxl;
  c_nreg _RG2; RG2T = ebxtp;
  c_nreg _RG3;
  c_nreg _RG4; RG4L = edxl;
  t_text* RG5t;
  i16 RG6w;
  t_palette palette[PAL16];
  i16 vw_10;
  i16 vw_14;
  i16 vw_18;
  i16 vw_1c;
  i16 parw01;
  i16 parw02;
  t_text* par_tp03;

  RG6w = RG1W;
  vw_1c = RG4W;
  RG5t = UPCAST(t_text, RG2P);
  vw_10 = lcon(0x10); // adj
  RG2P = ADRESSOF(i16, &vw_18);
  RG4P = ADRESSOF(i16, &vw_14);
  RG1L = DM2_QUERY_STR_METRICS(RG5t, RG4P16, RG2P16) ? 1 : 0;
  if (RG1L != 0)
  {
    DM2_COPY_SMALL_PALETTE(palette, paldat.palette);
    RG4L = unsignedlong(CUTX8(ddat.v1e12d2));
    RG3L = lcon(0xffffffff);
    DM2_query_B073(palette, RG4Blo, RG3W, RG3W, &vw_10);
    par_tp03 = RG5t;
    RG1L = unsignedlong(palettecolor_to_ui8(palette[E_COL00]));
    RG1Bhi |= lcon(0x40);
    put16(parw02, RG1W);
    RG1L = unsignedlong(palettecolor_to_ui8(palette[E_COL15]));
    put16(parw01, RG1W);
    RG3L = signedlong(vw_1c);
    RG1W = vw_14;
    RG1L <<= bcon(0x10);
    RG1L >>= bcon(0x11);
    RG4L = signedlong(RG6w) - RG1L;
    RG2L = signedlong(RG4W);
    DM2_DRAW_STRONG_TEXT(PIXELCAST(gfxsys.bitmapptr), getbmpheader(gfxsys.bitmapptr)->width, RG2W, RG3W, parw01, parw02, par_tp03);
  }
}

i32 DM2_gfxstr_3929_04e2(t_text* eaxtp, t_text* edxtp, i16* ebxpw, i32 ecxl)
{
  const char* first = eaxtp + *ebxpw;
  const char* cursor = first;
  const char* breakpoint = nullptr;
  const char* resume = nullptr;
  int width = 0;
  int break_width = 0;
  bool full_cell = false;
  while (*cursor && *cursor != '\n')
  {
    const char* current = cursor;
    unsigned code = zh::enabled ? zh::next(cursor) : static_cast<ui8>(*cursor++);
    const bool wide = zh::enabled && code >= 128;
    if (code == ' ' || (wide && width != 0))
    {
      breakpoint = current;
      resume = code == ' ' ? cursor : current;
      break_width = width;
    }
    const int next_width = width + strdat.gfxstrw4 +
      (width == 0 ? (wide ? 0 : -strdat.gfxstrw2) : (wide && !full_cell ? strdat.gfxstrw2 : 0));
    if ((width != 0 && next_width > ecxl) || cursor - first >= zh::text_capacity)
    {
      if (breakpoint)
      {
        cursor = breakpoint;
        width = break_width;
      }
      else
      {
        cursor = current;
        resume = current;
      }
      break;
    }
    width = next_width;
    full_cell |= wide;
    if (wide)
    {
      breakpoint = resume = cursor;
      break_width = width;
    }
  }
  const auto bytes = cursor - first;
  memcpy(edxtp, first, bytes);
  edxtp[bytes] = 0;
  *ebxpw += CUTX16(((*cursor && *cursor != '\n' && resume) ? resume : cursor) - first);
  return width;
}

void DM2_gfxstr_24a5_0732(i32 eaxl, i32 edxl, t_text* ebxtp)
{
  c_nreg _RG1; RG1L = eaxl;
  c_nreg _RG2; RG2T = ebxtp;
  c_nreg _RG3;
  c_nreg _RG4; RG4L = edxl;
  i16 RG5w;
  i16 RG6w;
  t_text tarr_00[zh::text_capacity];
  i16 vw_cc;
  i16 vw_d0;

  RG6w = RG1W;
  RG5w = RG4W;
  RG3P = RG2P;
  RG4L = 0;
  vw_cc = RG4W; // adj
  RG2P = ADRESSOF(i16, &vw_cc);
  RG4P = ADRESSOF(i16, &vw_d0);
  RG1L = DM2_QUERY_STR_METRICS(RG3T, RG4P16, RG2P16) ? 1 : 0;
  if (RG1L == 0)
    return;
  zh::copy_text(tarr_00, sizeof(tarr_00), ebxtp);
  for (t_text* p = tarr_00; *p; ++p)
  {
    if (*p >= 'A' && *p <= 'Z')
      *p -= 0x40;
    else if (static_cast<ui8>(*p) >= 0x7b && static_cast<ui8>(*p) <= 0x7f)
      *p -= 0x60;
  }
  RG2L = unsignedlong(palettecolor_to_ui8(paldat.palette[E_COL00]));
  RG4L = signedlong(RG5w);
  RG1W = vw_d0; // adj
  RG1L <<= bcon(0x10);
  RG1L >>= bcon(0x11);
  RG3L = signedlong(RG6w) - RG1L;
  RG1L = signedlong(RG3W);
  DM2_DRAW_VP_STR(RG1W, RG4W, RG2W, tarr_00);
}

// was SKW_3929_09fb
void DM2_DISPLAY_HINT_TEXT(i32 eaxl, t_text* edxtp)
{
  c_nreg _RG1; RG1L = eaxl;
  c_nreg _RG2;
  c_nreg _RG3;
  c_nreg _RG4; RG4T = edxtp;
  i8* RG5p;
  i16 RG61w;
  i16 RG62w;
  t_text tarr_00[zh::text_capacity];
  i16 vw_64;

  RG61w = RG1W;
  RG5p = RG4P;
  if (ddat.v1e1420 != 0)
  {
    DM2_SCROLLBOX_MESSAGE();
    RG4UBlo = palettecolor_to_ui8(paldat.palette[E_COL00]);
    RG4L = unsignedlong(RG4Blo);
    DM2_FILL_ENTIRE_PICT(gfxsys.pictbuff, ui8_to_pixel(RG4UBlo));
    RG2L = 0;
    ddat.v1e1420 = RG2W;
  }
  RG62w = unsignedword(palettecolor_to_ui8(paldat.palette[RG61w]));
  RG3L = 0;
  vw_64 = RG3W;
  //m_45AA0:
  for (;;)
  {
    RG1L = signedlong(vw_64);
    if (byte_at(RG5p + RG1L) == 0)
      break;
    RG1W = ddat.v1d2744 - ddat.v1d70ea;
    RG3L = signedlong(RG1W);
    RG2P = ADRESSOF(i16, &vw_64);
    RG4P = ADRESSOF(t_text, tarr_00);
    RG1L = DM2_gfxstr_3929_04e2(UPCAST(t_text, RG5p), RG4T, RG2P16, RG3L);
    RG2L = RG1L;
    RG1P = RG5p + signedlong(vw_64);
    RG4L = unsignedlong(byte_at(RG1P));
    if (RG4L == lcon(0xa))
    {
      DM2_gfxmain_3929_0914();
      DM2_gfxmain_3929_0929(RG62w, tarr_00);
      RG4L = 0;
      ddat.v1d70ea = RG4W;
      vw_64++;
      continue;
    }
    //m_45B03:
    if (RG4Blo != 0)
    {
      DM2_gfxmain_3929_0929(RG62w, tarr_00);
      DM2_gfxmain_3929_0914();
      ddat.v1d70ea = lcon(0xc);
      continue;
    }
    //m_45B26:
    DM2_gfxmain_3929_0929(RG62w, tarr_00);
    ddat.v1d70ea += RG2W;
  }
  //m_45B3E:
  if (ddat.v1e1420 != 0)
  {
    DM2_SCROLLBOX_MESSAGE();
    DM2_FILL_ENTIRE_PICT(gfxsys.pictbuff, palettecolor_to_pixel(paldat.palette[E_COL00]));
    ddat.v1e1420 = wcon(0x0);
  }
}

// was DM2_gfxmain_44c8_1c99, TODO: tell SPX new name
void DM2_SCROLLBOX_MESSAGE(void)
{
  c_rect blitrect;

  DM2_HIDE_MOUSE();
  DM2_QUERY_EXPANDED_RECT(15, &blitrect);
  blitter.blit_within_screen(gfxsys.dm2screen, &blitrect, ddat.v1d2746);
  blitrect.y += blitrect.h - strdat.gfxstrw1;
  blitrect.h = strdat.gfxstrw1;

  blit_toscreen(
    PIXELCAST(gfxsys.pictbuff),
    &blitrect,
    0,
    0,
    /*TAG srcw*/ ddat.v1d2744,
    NOALPHA,
    BLITMODE0,
    BPP_8,
    BPP_8);

  DM2_SHOW_MOUSE();
}
