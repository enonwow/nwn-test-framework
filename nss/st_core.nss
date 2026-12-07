// st_core: logging and check counters of a test bot (test modules only).
// Every line goes to the client log as "<prefix> ...". The prefix is the module string ST_PREFIX
// (default "STLOG"); set it once: SetLocalString(GetModule(), "ST_PREFIX", "MYBOT");
// Checks log "<prefix> PASS|FAIL <name> | <info>"; StSummary logs
// "<prefix> SUMMARY <n> checks, <f> FAIL". StDone (summary + end code 24) lives in st_shot,
// because it sends a pixel code; include lib_selftest to get everything.

// The log prefix of this run: module string ST_PREFIX, or "STLOG" when it is not set.
string StPrefix()
{
    string sP = GetLocalString(GetModule(), "ST_PREFIX");
    return sP == "" ? "STLOG" : sP;
}

// Writes one bot line "<prefix> <s>" to the log.
void StLog(string s)
{
    WriteTimestampedLogEntry(StPrefix() + " " + s);
}

// Same as StLog; kept for bots that use the older name.
void StNote(string s)
{
    StLog(s);
}

// Logs PASS or FAIL for one check and counts it; sInfo follows " | " when not empty.
void StCheck(string sName, int bOk, string sInfo = "")
{
    StLog((bOk ? "PASS " : "FAIL ") + sName + (sInfo == "" ? "" : " | " + sInfo));
    if(!bOk) SetLocalInt(GetModule(), "ST_FAIL", GetLocalInt(GetModule(), "ST_FAIL") + 1);
    SetLocalInt(GetModule(), "ST_N", GetLocalInt(GetModule(), "ST_N") + 1);
}

// TRUE when s is 1..40 characters of A-Z a-z 0-9 _ . - (a shot or request name becomes part of a file name).
int StNameOk(string s)
{
    int n = GetStringLength(s), i;
    if(n < 1 || n > 40) return FALSE;
    for(i = 0; i < n; i++)
        if(FindSubString("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-", GetSubString(s, i, 1)) < 0) return FALSE;
    return TRUE;
}

// Logs the SUMMARY line (checks run, FAIL count) without the done signal.
void StSummary()
{
    StLog("SUMMARY " + IntToString(GetLocalInt(GetModule(), "ST_N")) + " checks, "
          + IntToString(GetLocalInt(GetModule(), "ST_FAIL")) + " FAIL");
}
