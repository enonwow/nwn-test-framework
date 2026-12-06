// nui_ev: module OnNuiEvent handler of the test copy (set at run time by nui_bot).
// Button "btn" click -> NuiExPress; a change of a watched bind -> module int NUIEX_WATCH_<bind> + 1.
#include "nui_win"

void main()
{
    object oPC = NuiGetEventPlayer();
    int nTok = NuiGetEventWindow();
    if(NuiGetWindowId(oPC, nTok) != NUIEX_WIN) return;
    string sType = NuiGetEventType(), sElem = NuiGetEventElement();
    if(sType == "click" && sElem == "btn") NuiExPress(oPC, nTok);
    else if(sType == "watch")
    {
        string sK = "NUIEX_WATCH_" + sElem;
        SetLocalInt(GetModule(), sK, GetLocalInt(GetModule(), sK) + 1);
    }
}
