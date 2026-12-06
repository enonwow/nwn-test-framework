// st_click: real mouse and keyboard input requested from the runner (test modules only).
// Channel: campaign database "st_click" in the client profile.
//   table c, values in this order: id, x, y, x2, y2, hover ms, text, name; one row per request.
//   table m(dry): written by the runner; 1 (or no row) = the runner does not click.
// Coordinates are client pixels (= NUI pixels at UI scale 1.0). sTxt: "" click, "#hover" move
// and wait nHover ms then shoot, "#drag" press at x,y and release at x2,y2, any other text =
// click into the field and type it (the field is cleared with End + 12 x Backspace first), "#wheel" turn the
// wheel nHover steps (-10..10) at x,y, "#key:<name>" one key (Enter, Escape, Tab, F1.., letters, digits).
// Each request leaves click_<id>_<name>.png. sName has no spaces.
#include "st_core"

// Queues one input request for the runner and logs "click <id> <name> at x,y[ text][ to x2,y2]".
void StClick(int x, int y, string sName, string sTxt = "", int nHover = 0, int x2 = 0, int y2 = 0)
{
    if(FindSubString(sName, " ") >= 0) { StCheck("click_valid " + sName, FALSE, "no space in the name"); return; }
    int n = GetLocalInt(GetModule(), "ST_CLICK") + 1;
    SetLocalInt(GetModule(), "ST_CLICK", n);
    sqlquery q = SqlPrepareQueryCampaign("st_click", "INSERT INTO c VALUES(@i, @x, @y, @x2, @y2, @h, @t, @n)");
    SqlBindInt(q, "@i", n); SqlBindInt(q, "@x", x); SqlBindInt(q, "@y", y); SqlBindInt(q, "@x2", x2); SqlBindInt(q, "@y2", y2);
    SqlBindInt(q, "@h", nHover); SqlBindString(q, "@t", sTxt); SqlBindString(q, "@n", sName);
    SqlStep(q);
    StLog("click " + IntToString(n) + " " + sName + " at " + IntToString(x) + "," + IntToString(y) + (sTxt == "" ? "" : " " + sTxt)
          + (x2 > 0 ? " to " + IntToString(x2) + "," + IntToString(y2) : ""));
}

// TRUE when the runner does not click (dry mode or no click mode): do the same step by script.
int StClickDry()
{
    sqlquery q = SqlPrepareQueryCampaign("st_click", "SELECT dry FROM m");
    return SqlStep(q) ? SqlGetInt(q, 0) : TRUE;
}
