#pragma once
// The panel's inclusive Y window must cover the whole glyph on every tick.
namespace clockLayout {
#ifdef MOSHI_P2
constexpr int digitY=71;
#else
constexpr int digitY=80;
#endif
constexpr int digitHeight=114, digitWidth=72;
constexpr int firstRow=digitY, lastRow=digitY+digitHeight-1;
static_assert(firstRow>37 && lastRow<236,"Clock must fit between the rules");
}
