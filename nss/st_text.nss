// st_text: text checks against the TLK the client really loaded (test modules only).
// Rows of the module's own custom TLK have StrRefs from 0x01000000 up; StTlk(row) reads them,
// whichever custom TLK and language edition the module uses.
#include "st_core"

const int ST_TLK_CUSTOM = 0x01000000;

// The text of row nRow of the module's custom TLK, as the client has it.
string StTlk(int nRow)
{
    return GetStringByStrRef(ST_TLK_CUSTOM + nRow);
}

// Checks sGot against StrRef nStrRef (>= 0) as the client has it, else against the literal sWant.
// FAILS WHEN: sGot differs from that TLK text, or (no StrRef) from sWant, or the expected text is empty
// (a missing StrRef reads as "" and would match an empty sGot).
void StCheckText(string sName, string sGot, string sWant, int nStrRef = -1)
{
    if(nStrRef >= 0)
    {
        string sW = GetStringByStrRef(nStrRef);
        if(sW == "") { StCheck(sName, FALSE, "TLK " + IntToString(nStrRef) + " is empty or missing; got \"" + sGot + "\""); return; }
        StCheck(sName, sGot == sW, sGot == sW ? "" : "got \"" + sGot + "\", TLK " + IntToString(nStrRef) + " \"" + sW + "\"");
        return;
    }
    if(sWant == "") { StCheck(sName, FALSE, "expected text is empty; got \"" + sGot + "\""); return; }
    StCheck(sName, sGot == sWant, sGot == sWant ? "" : "got \"" + sGot + "\", want \"" + sWant + "\"");
}

// Checks sGot against row nRow of the module's custom TLK.
// FAILS WHEN: sGot differs from that row, or the row is empty (missing in the loaded TLK).
void StCheckTlk(string sName, string sGot, int nRow)
{
    string sW = StTlk(nRow);
    int bOk = sW != "" && sGot == sW;
    StCheck(sName, bOk, bOk ? "" : "got \"" + sGot + "\", custom TLK row " + IntToString(nRow) + " \"" + sW + "\"");
}
