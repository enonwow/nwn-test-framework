// cap_panels: engine panel group of the capability suite (runs last). Effects come through the module
// OnPlayerGuiEvent and OnPlayerChat (both set to cap_ev by cap_main):
// - inventory, character sheet, spellbook: the panel is disabled first (SetGuiPanelDisabled), so the key
//   fires GUIEVENT_DISABLED_PANEL_ATTEMPT_OPEN with the panel number and nothing stays open;
// - journal and map: the key opens the panel (GUIEVENT_JOURNAL_OPEN / GUIEVENT_MINIMAP_OPEN), a second
//   press closes it;
// - chat: Enter, text into the chat entry, Enter; the message must arrive in OnPlayerChat.
// Timeline per step: input at t, check at t+Wait(i), next step 1 s later.
// I, C, B 4 s each, J 5, M 5, chat 13, Escape 5, quickbar skipped, 1 s start: about 42 s.
#include "cap_inc"

// ---- coordinates: measured at 1280x960, UI scale 1.0 (first guesses, verify on click frames) ----
const int CAP_KEY_X = 640;      // key presses: any point inside the client, away from windows
const int CAP_KEY_Y = 480;
const int CAP_CHAT_X = 200;     // the chat entry line, bottom left of the screen
const int CAP_CHAT_Y = 915;
// ---- end of coordinates ----

const string CAP_CHAT_TEXT = "capchat7";
const int CAP_PANEL_STEPS = 8;

string StepName(int i)
{
    switch(i)
    {
        case 0: return "panel_inventory"; case 1: return "panel_character"; case 2: return "panel_spellbook";
        case 3: return "panel_journal";   case 4: return "panel_map";       case 5: return "panel_chat";
        case 6: return "panel_escape";
    }
    return "panel_quickbar";
}

string Key(int i)
{
    switch(i)
    {
        case 0: return "I"; case 1: return "C"; case 2: return "B"; case 3: return "J"; case 4: return "M";
    }
    return "Escape";
}

int Panel(int i)
{
    switch(i)
    {
        case 0: return GUI_PANEL_INVENTORY; case 1: return GUI_PANEL_CHARACTERSHEET; case 2: return GUI_PANEL_SPELLBOOK;
        case 3: return GUI_PANEL_JOURNAL;
    }
    return GUI_PANEL_MINIMAP;
}

int Gui(int nType, int nInt = -1)
{
    string sK = "CAP_GUI_" + IntToString(nType) + (nInt < 0 ? "" : "_" + IntToString(nInt));
    return GetLocalInt(GetModule(), sK);
}

float Wait(int i)
{
    switch(i)
    {
        case 3: case 4: case 6: return 4.0;
        case 5: return 12.0;
    }
    return 3.0;
}

void Input(int i)
{
    string s = StepName(i);
    if(i <= 2) StClick(CAP_KEY_X, CAP_KEY_Y, s, "#key:" + Key(i));
    else if(i <= 4)
    {
        StClick(CAP_KEY_X, CAP_KEY_Y, s, "#key:" + Key(i));
        StClick(CAP_KEY_X, CAP_KEY_Y, s + "_again", "#key:" + Key(i));
    }
    else if(i == 5)
    {
        StClick(CAP_KEY_X, CAP_KEY_Y, "panel_chat_focus", "#key:Enter");
        StClick(CAP_CHAT_X, CAP_CHAT_Y, s, CAP_CHAT_TEXT);
        StClick(CAP_CHAT_X, CAP_CHAT_Y, "panel_chat_send", "#key:Enter");
    }
}

void Check(int i)
{
    string s = StepName(i), sSent = "key " + Key(i);
    object oMod = GetModule();
    int bPre = GetEventScript(oMod, EVENT_SCRIPT_MODULE_ON_PLAYER_GUIEVENT) == "cap_ev";
    int nTry = Gui(GUIEVENT_DISABLED_PANEL_ATTEMPT_OPEN, Panel(i));
    if(i <= 2) CapResult(s, bPre, nTry > 0, sSent + " (panel disabled)", "attempt-open events " + IntToString(nTry));
    else if(i == 3)
    {
        int n = Gui(GUIEVENT_JOURNAL_OPEN);
        CapResult(s, bPre, n + nTry > 0, sSent + " twice", "journal open events " + IntToString(n));
    }
    else if(i == 4)
    {
        int n = Gui(GUIEVENT_MINIMAP_OPEN);
        CapResult(s, bPre, n + nTry > 0, sSent + " twice", "map open events " + IntToString(n));
    }
    else if(i == 5)
    {
        string sGot = GetLocalString(oMod, "CAP_CHAT");
        bPre = bPre && GetEventScript(oMod, EVENT_SCRIPT_MODULE_ON_PLAYER_CHAT) == "cap_ev";
        CapResult(s, bPre, sGot == CAP_CHAT_TEXT, "Enter, text '" + CAP_CHAT_TEXT + "' into the chat entry, Enter",
                  "chat '" + sGot + "', chat bar focus events " + IntToString(Gui(GUIEVENT_CHATBAR_FOCUS)));
    }
    else if(i == 6) CapSkip(s, "Escape opens the options menu, which pauses a single-player game and the bot with it");
    else CapSkip(s, "no script readback of a quickbar slot click");
}

void Step(int i)
{
    if(i >= CAP_PANEL_STEPS) { CapNext(); return; }
    if(i == 7) { Check(i); DelayCommand(1.0, Step(i + 1)); return; }
    Input(i);
    DelayCommand(Wait(i), Check(i));
    DelayCommand(1.0 + Wait(i), Step(i + 1));
}

void main()
{
    object oPC = CapPC();
    SetGuiPanelDisabled(oPC, GUI_PANEL_INVENTORY, TRUE);
    SetGuiPanelDisabled(oPC, GUI_PANEL_CHARACTERSHEET, TRUE);
    SetGuiPanelDisabled(oPC, GUI_PANEL_SPELLBOOK, TRUE);
    DelayCommand(1.0, Step(0));
}
