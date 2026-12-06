// cap_inc: shared helpers of the capability suite (include only, no main).
// Result model, one line per capability (names nui_*, world_*, panel_*):
//   CAP PASS <name>                       effect read back by script
//   CAP FAIL <name> | precondition: ...   the suite itself is broken (window or object not made)
//   CAP UNSUPPORTED <name> | <sent>       precondition fine, input sent, no effect (not counted as a check)
//   CAP SHOT_ONLY <name> | <sent>         no script readback exists; judge the click frames
//   CAP SKIP <name> | <why>               not run
// In dry mode (StClickDry) only the precondition is checked: "PASS <name> | dry: precondition only".
#include "lib_selftest"

const string CAP_WIN = "capwin";

object CapPC() { return GetFirstPC(); }

int CapDry() { return GetLocalInt(GetModule(), "CAP_DRY"); }

void CapResult(string sName, int bPre, int bEffect, string sSent, string sInfo)
{
    if(!bPre) StCheck(sName, FALSE, "precondition: " + sInfo);
    else if(CapDry()) StCheck(sName, TRUE, "dry: precondition only");
    else if(bEffect) StCheck(sName, TRUE, sInfo);
    else StNote("UNSUPPORTED " + sName + " | " + sSent + " (" + sInfo + ")");
}

void CapShotOnly(string sName, string sSent) { StNote("SHOT_ONLY " + sName + " | " + sSent); }

void CapSkip(string sName, string sWhy) { StNote("SKIP " + sName + " | " + sWhy); }

// Runs the next group of module string CAP_ORDER ("cap_nui cap_world cap_panels"); StDone after the last.
void CapNext()
{
    object oMod = GetModule();
    string s = GetLocalString(oMod, "CAP_ORDER");
    if(s == "") { DelayCommand(1.5, StDone()); return; }
    int n = FindSubString(s, " ");
    string sNext = n < 0 ? s : GetStringLeft(s, n);
    SetLocalString(oMod, "CAP_ORDER", n < 0 ? "" : GetSubString(s, n + 1, 999));
    StLog("group " + sNext);
    DelayCommand(1.0, ExecuteScript(sNext, oMod));
}
