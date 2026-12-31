const
  FrameTimer = $4747;
  Primary = 1;
  CancelAction = 3;
  PaintMsg = $000F;
  PrintClientMsg = $0318;
  UiStateMsg = $0129;
  StateMsg = $00F2;
  LeaveMsg = $02A3;
type
  TContrastInfo = record
    Size, Flags, Scheme: Cardinal;
  end;
  TMouseTrack = record
    Size, Flags, Wnd, Delay: Cardinal;
  end;
  TButtonFrame = record
    Widget: TNewButton;
    Wnd: HWND;
    Hot: Boolean;
    FromColor, CurrentColor, ToColor: TColor;
    Started, Duration: Cardinal;
  end;
var
  Buttons: array[1..4] of TButtonFrame;
  PaintCallback, CueCallback: LongWord;
  CueTargets: array[1..5] of HWND;
  UseMotion: Boolean;

function AddHook(H: HWND; Proc, Id, Data: LongWord): Boolean;
  external 'SetWindowSubclass@comctl32.dll stdcall';
function DropHook(H: HWND; Proc, Id: LongWord): Boolean;
  external 'RemoveWindowSubclass@comctl32.dll stdcall';
function NativeButton(H: HWND; Msg,W,L: LongWord): LongWord;
  external 'DefSubclassProc@comctl32.dll stdcall';
function TrackExit(var Track: TMouseTrack): Boolean;
  external 'TrackMouseEvent@user32.dll stdcall';
function ContrastSetting(Action, Size: Cardinal; var Info: TContrastInfo; Mode: Cardinal): Boolean;
  external 'SystemParametersInfoW@user32.dll stdcall';
function MotionSetting(Action, Size: Cardinal; var OnFlag: LongWord; Mode: Cardinal): Boolean;
  external 'SystemParametersInfoW@user32.dll stdcall';
function FrameClock: Cardinal;
  external 'GetTickCount@kernel32.dll stdcall';
function StartFrames(H: HWND; Id, Millis, Proc: LongWord): LongWord;
  external 'SetTimer@user32.dll stdcall';
function StopFrames(H: HWND; Id: LongWord): Boolean;
  external 'KillTimer@user32.dll stdcall';
function Dirty(H: HWND; Rect, Erase: LongWord): Boolean;
  external 'InvalidateRect@user32.dll stdcall';
function Validate(H: HWND; Rect: LongWord): Boolean;
  external 'ValidateRect@user32.dll stdcall';
function WindowDC(H: HWND): LongWord;
  external 'GetDC@user32.dll stdcall';
function FreeDC(H: HWND; DC: LongWord): Integer;
  external 'ReleaseDC@user32.dll stdcall';
function LabelText(DC: LongWord; S: String; N: Integer; var R: TRect; Flags: Cardinal): Integer;
  external 'DrawTextW@user32.dll stdcall';
function Smooth(DC: LongWord; Mode: Integer): Integer;
  external 'SetStretchBltMode@gdi32.dll stdcall';
function ResizeCopy(Dest: LongWord; X,Y,W,H: Integer; Src: LongWord; SX,SY,SW,SH: Integer; Op: LongWord): Boolean;
  external 'StretchBlt@gdi32.dll stdcall';

function ButtonFill(I: Integer; Down: Boolean): TColor;
begin
  if not Buttons[I].Widget.Enabled then Result := $F7F6F4
  else if I = Primary then begin
    Result := $507900;
    if Buttons[I].Hot then Result := $5C8900;
    if Down then Result := $436000;
  end else begin
    Result := $F5F4F2;
    if I = CancelAction then Result := clWhite;
    if Buttons[I].Hot then Result := $ECEDE7;
    if Down then Result := $E1E4DA;
  end;
end;

function BlendColor(A,B: TColor; T: Integer): TColor;
var K,Mask: Integer;
begin
  Result := 0;
  for K := 0 to 2 do begin
    Mask := 8*K;
    Result := Result or (((((A shr Mask) and 255)*(256-T) +
      ((B shr Mask) and 255)*T + 128) div 256) shl Mask);
  end;
end;

procedure Transition(I: Integer);
var Down: Boolean; Goal: TColor;
begin
  with Buttons[I] do begin
    Down := (SendMessage(Wnd,StateMsg,0,0) and 4) <> 0;
    Goal := ButtonFill(I,Down);
    if Goal = ToColor then Exit;
    FromColor := CurrentColor;
    ToColor := Goal;
    Started := FrameClock;
    if Down then begin
      Duration := 72;
      { React on the very first frame even for a short tap. }
      FromColor := BlendColor(FromColor,Goal,96);
      CurrentColor := FromColor;
      Dirty(Wnd,0,0);
    end else Duration := 144;
    if UseMotion and Widget.Enabled and (StartFrames(Wnd,FrameTimer,15,0) <> 0) then Exit;
    CurrentColor := Goal;
    StopFrames(Wnd,FrameTimer);
    Dirty(Wnd,0,0);
  end;
end;

procedure AnimateButton(I: Integer);
var Elapsed: Cardinal; T: Integer;
begin
  with Buttons[I] do begin
    Elapsed := FrameClock;
    if Elapsed < Started then Elapsed := Duration
    else Elapsed := Elapsed - Started;
    if Elapsed >= Duration then begin
      StopFrames(Wnd,FrameTimer);
      CurrentColor := ToColor;
    end else begin
      T := 256-(Elapsed*256 div Duration);
      CurrentColor := BlendColor(FromColor,ToColor,256-T*T div 256);
    end;
    Dirty(Wnd,0,0);
  end;
end;

function BoxArea(Left,Top,Right,Bottom: Integer): TRect;
begin
  Result.Left := Left; Result.Top := Top;
  Result.Right := Right; Result.Bottom := Bottom;
end;

procedure Pill(Shape: TBitmap; Radius,Gap: Integer; Fill: TColor);
begin
  Shape.Canvas.Pen.Color := Fill;
  Shape.Canvas.Brush.Color := Fill;
  Shape.Canvas.RoundRect(Gap,Gap,Shape.Width-Gap,Shape.Height-Gap,Radius-Gap*2,Radius-Gap*2);
end;

procedure DrawAction(I: Integer; DC: LongWord);
var
  Buf, Shape: TBitmap;
  W,H,Inset,Radius,Flags,State,Cues: Integer;
  TextBox: TRect;
  Tone: TColor;
  Focused: Boolean;
begin
  W := Buttons[I].Widget.Width;
  H := Buttons[I].Widget.Height;
  if (W < 1) or (H < 1) then Exit;
  State := SendMessage(Buttons[I].Wnd,StateMsg,0,0);
  Cues := SendMessage(Buttons[I].Wnd,UiStateMsg,0,0);
  Focused := ((State and 12) = 8) and ((Cues and 1) = 0);
  Buf := TBitmap.Create;
  Shape := TBitmap.Create;
  try
    Buf.Width := W; Buf.Height := H;
    Shape.Width := W*3; Shape.Height := H*3;
    Shape.Canvas.Brush.Color := clWhite;
    Shape.Canvas.FillRect(BoxArea(0,0,W*3,H*3));
    Radius := U(30)*3;
    Inset := U(3)*3;
    Pill(Shape,Radius,Inset,Buttons[I].CurrentColor);
    { Downsample the rounded background only. Keep the system font at device DPI. }
    Smooth(Buf.Canvas.Handle,4);
    ResizeCopy(Buf.Canvas.Handle,0,0,W,H,Shape.Canvas.Handle,0,0,W*3,H*3,$CC0020);
    Tone := Ink;
    if I = Primary then Tone := clWhite;
    if I = CancelAction then Tone := Dim;
    if not Buttons[I].Widget.Enabled then Tone := $857F79;
    Face(Buf.Canvas.Font,15,Tone,I = Primary);
    if Focused then Buf.Canvas.Font.Style := [fsUnderline];
    Buf.Canvas.Brush.Style := bsClear;
    TextBox := BoxArea(0,0,W,H);
    Flags := 1+4+32;
    if (Cues and 2) <> 0 then Flags := Flags + $100000;
    LabelText(Buf.Canvas.Handle,Buttons[I].Widget.Caption,-1,TextBox,Flags);
    ResizeCopy(DC,0,0,W,H,Buf.Canvas.Handle,0,0,W,H,$CC0020);
  finally
    Shape.Free;
    Buf.Free;
  end;
end;

function ButtonProc(H: HWND; Msg,W,L,Id,Data: LongWord): LongWord;
var T: TMouseTrack; DC: LongWord;
begin
  Result := 0;
  if Msg = $82 then begin
    StopFrames(H,FrameTimer);
    DropHook(H,PaintCallback,Id);
    Buttons[Id].Wnd := 0;
  end else if Msg = PaintMsg then begin
    DC := WindowDC(H);
    try
      DrawAction(Id,DC);
      Validate(H,0);
    finally
      FreeDC(H,DC);
    end;
    Exit;
  end else if Msg = PrintClientMsg then begin
    DrawAction(Id,W);
    Exit;
  end else if Msg = $14 then begin
    Result := 1;
    Exit;
  end else if (Msg = $113) and (W = FrameTimer) then begin
    AnimateButton(Id);
    Exit;
  end else if (Msg = $200) and not Buttons[Id].Hot then begin
    T.Size := 16; T.Flags := 2; T.Wnd := H; T.Delay := 0;
    Buttons[Id].Hot := TrackExit(T);
    Transition(Id);
  end else if (Msg = LeaveMsg) or (Msg = $18) then begin
    Buttons[Id].Hot := False;
    Transition(Id);
  end;
  { Hide keyboard cues on pointer input. Tab restores them through the dialog manager. }
  if Msg = $201 then SendMessage(WizardForm.Handle,$127,$10001,0);
  Result := NativeButton(H,Msg,W,L);
  if Buttons[Id].Wnd = 0 then Exit;
  case Msg of
    $F3,$201,$202,$215,$100,$101,$0A: Transition(Id);
    $07,$08,$128: Dirty(H,0,0);
  end;
end;

function CueProc(H: HWND; Msg,W,L,Id,Data: LongWord): LongWord;
begin
  if Msg = $82 then begin
    DropHook(H,CueCallback,Id);
    CueTargets[Id] := 0;
  end;
  if (Msg = $201) or (Msg = $203) then begin
    SendMessage(WizardForm.Handle,$127,$10001,0);
    SendMessage(H,$128,$10001,0);
  end;
  Result := NativeButton(H,Msg,W,L);
end;

procedure StyleWizardButtons;
var I: Integer; OnFlag: LongWord; Info: TContrastInfo;
begin
  if WizardSilent then Exit;
  Info.Size := 12;
  if ContrastSetting($42,Info.Size,Info,0) and ((Info.Flags and 1) <> 0) then Exit;
  UseMotion := MotionSetting($1042,0,OnFlag,0) and (OnFlag <> 0);
  CueCallback := CreateCallback(@CueProc);
  CueTargets[1] := DesktopChoice.Handle;
  CueTargets[2] := StartChoice.Handle;
  CueTargets[3] := TorrentChoice.Handle;
  CueTargets[4] := MagnetChoice.Handle;
  CueTargets[5] := WizardForm.RunList.Handle;
  for I := 1 to 5 do AddHook(CueTargets[I],CueCallback,I,0);
  PaintCallback := CreateCallback(@ButtonProc);
  Buttons[1].Widget := WizardForm.NextButton;
  Buttons[2].Widget := WizardForm.BackButton;
  Buttons[3].Widget := WizardForm.CancelButton;
  Buttons[4].Widget := WizardForm.DirBrowseButton;
  for I := 1 to 4 do begin
    Buttons[I].Wnd := Buttons[I].Widget.Handle;
    Buttons[I].CurrentColor := ButtonFill(I,False);
    Buttons[I].ToColor := Buttons[I].CurrentColor;
    AddHook(Buttons[I].Wnd,PaintCallback,I,0);
  end;
end;

procedure DeinitializeSetup;
var I: Integer;
begin
  for I := 1 to 5 do if CueTargets[I] <> 0 then
    DropHook(CueTargets[I],CueCallback,I);
  for I := 1 to 4 do if Buttons[I].Wnd <> 0 then begin
    StopFrames(Buttons[I].Wnd,FrameTimer);
    DropHook(Buttons[I].Wnd,PaintCallback,I);
  end;
end;
