// cap_world: world group of the capability suite. Before each step the player jumps back to where the
// group started (same facing), so every object stands at the same screen point. The camera is never
// set by script; it is changed only by input (wheel). Objects come from base-game blueprints.
// Timeline per step: prepare at t, input at t+1.5, check at t+1.5+Wait(i), next step 1 s later.
// placeable 8.5 s, npc 8.5, ground 7.5, wasd 5.5, zoom 6.5, the skipped steps 1 s each: about 40 s.
#include "cap_inc"

// ---- coordinates: measured at 1280x960, UI scale 1.0 (first guesses, verify on click frames) ----
// The camera is assumed behind the player, the player at the screen centre (640,480).
const int CAP_AHEAD_X = 640;    // an object placed 5 m ahead of the player (signpost, NPC)
const int CAP_AHEAD_Y = 330;
const int CAP_GROUND_X = 790;   // open ground 150 px right of the player
const int CAP_GROUND_Y = 480;
const int CAP_CENTRE_X = 640;   // key presses and the zoom wheel (any point inside the client)
const int CAP_CENTRE_Y = 480;
// ---- end of coordinates ----

const float CAP_AHEAD_M = 5.0;
const int CAP_WORLD_STEPS = 8;

location Start() { return GetLocalLocation(GetModule(), "CAP_START"); }

float Moved() { return GetDistanceBetweenLocations(GetLocation(CapPC()), Start()); }

string StepName(int i)
{
    switch(i)
    {
        case 0: return "world_placeable"; case 1: return "world_npc"; case 2: return "world_door";
        case 3: return "world_ground";    case 4: return "world_wasd"; case 5: return "world_zoom";
        case 6: return "world_pause";
    }
    return "world_quickbar";
}

void BackToStart()
{
    object oPC = CapPC();
    AssignCommand(oPC, ClearAllActions(TRUE));
    AssignCommand(oPC, JumpToLocation(Start()));
}

// a placeable or creature from a base-game blueprint, 5 m ahead of the start point, facing the player
object Ahead(int nType, string sResRef)
{
    location l = Start();
    float f = GetFacingFromLocation(l);
    vector v = GetPositionFromLocation(l) + AngleToVector(f) * CAP_AHEAD_M;
    object o = CreateObject(nType, sResRef, Location(GetAreaFromLocation(l), v, f + 180.0), FALSE, "CAP_OBJ");
    SetPlotFlag(o, TRUE);
    SetLocalObject(GetModule(), "CAP_OBJ", o);
    return o;
}

void Prepare(int i)
{
    BackToStart();
    if(i == 0)
    {
        object o = Ahead(OBJECT_TYPE_PLACEABLE, "plc_signpost");
        SetUseableFlag(o, TRUE);
        SetEventScript(o, EVENT_SCRIPT_PLACEABLE_ON_USED, "cap_ev");
        DelayCommand(1.0, StShot("shot_world_start"));
    }
    else if(i == 1)
    {
        object o = Ahead(OBJECT_TYPE_CREATURE, "nw_commale");
        SetEventScript(o, EVENT_SCRIPT_CREATURE_ON_DIALOGUE, "cap_ev");
        SetEventScript(o, EVENT_SCRIPT_CREATURE_ON_HEARTBEAT, "");   // stands still where it was placed
    }
}

float Wait(int i)
{
    switch(i)
    {
        case 0: case 1: return 6.0;
        case 3: return 5.0;
        case 5: return 4.0;
    }
    return 3.0;
}

void Input(int i)
{
    string s = StepName(i);
    switch(i)
    {
        case 0: case 1: StClick(CAP_AHEAD_X, CAP_AHEAD_Y, s); return;
        case 3: StClick(CAP_GROUND_X, CAP_GROUND_Y, s); return;
        case 4: StClick(CAP_CENTRE_X, CAP_CENTRE_Y, s, "#key:W"); return;
        case 5:
            StClick(CAP_CENTRE_X, CAP_CENTRE_Y, "world_zoom_in", "#wheel", 3);
            StClick(CAP_CENTRE_X, CAP_CENTRE_Y, "world_zoom_out", "#wheel", -3);
            return;
    }
}

void Check(int i)
{
    string s = StepName(i);
    object oPC = CapPC(), oObj = GetLocalObject(GetModule(), "CAP_OBJ");
    int bPC = GetIsObjectValid(GetArea(oPC));
    string sM = "moved " + FloatToString(Moved(), 0, 2) + " m";
    switch(i)
    {
        case 0:
        {
            int n = GetLocalInt(GetModule(), "CAP_WEV_" + IntToString(EVENT_SCRIPT_PLACEABLE_ON_USED));
            CapResult(s, GetIsObjectValid(oObj) && GetUseableFlag(oObj), n > 0, "left click on the signpost",
                      GetIsObjectValid(oObj) ? "OnUsed " + IntToString(n) : "plc_signpost not created");
            break;
        }
        case 1:
        {
            int n = GetLocalInt(GetModule(), "CAP_WEV_" + IntToString(EVENT_SCRIPT_CREATURE_ON_DIALOGUE));
            CapResult(s, GetIsObjectValid(oObj), n > 0, "left click on the NPC",
                      GetIsObjectValid(oObj) ? "OnConversation " + IntToString(n) : "nw_commale not created");
            break;
        }
        case 2: CapSkip(s, "doors cannot be created by script"); break;
        case 3: CapResult(s, bPC, Moved() > 1.0, "left click on the ground", sM); break;
        case 4: CapResult(s, bPC, Moved() > 0.1, "key W (down and up, no hold)", sM); break;
        case 5: if(bPC) CapShotOnly(s, "wheel +3 then -3 at the centre"); else CapResult(s, FALSE, FALSE, "", "no player"); break;
        case 6: CapSkip(s, "a working pause stops the bot timeline and nothing unpauses by script"); break;
        case 7: CapSkip(s, "no script readback of a quickbar slot or hotkey"); break;
    }
    if(GetIsObjectValid(oObj)) DestroyObject(oObj);
}

void Step(int i)
{
    if(i >= CAP_WORLD_STEPS) { BackToStart(); CapNext(); return; }
    if(i == 2 || i >= 6) { Check(i); DelayCommand(1.0, Step(i + 1)); return; }
    Prepare(i);
    DelayCommand(1.5, Input(i));
    DelayCommand(1.5 + Wait(i), Check(i));
    DelayCommand(2.5 + Wait(i), Step(i + 1));
}

void main()
{
    SetLocalLocation(GetModule(), "CAP_START", GetLocation(CapPC()));
    Step(0);
}
