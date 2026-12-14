"""Windows host agent. Shares screen only after local operator starts and approves each viewer."""
import asyncio, json, os, sys, threading
import websockets
from aiortc import RTCPeerConnection, RTCSessionDescription, RTCIceCandidate, VideoStreamTrack
from aiortc.sdp import candidate_from_sdp
from av import VideoFrame
import mss, numpy as np
import pyautogui
from fractions import Fraction

SERVER=os.getenv('RATITOOLS_REMOTE_WS','ws://127.0.0.1:8000/ws')
class ScreenTrack(VideoStreamTrack):
    def __init__(self): super().__init__(); self.sct=mss.mss(); self.monitor=self.sct.monitors[1]
    async def recv(self):
        pts,time_base=await self.next_timestamp(); shot=self.sct.grab(self.monitor)
        frame=VideoFrame.from_ndarray(np.array(shot)[:,:,:3],format='bgr24'); frame.pts=pts; frame.time_base=time_base
        return frame

async def run():
    async with websockets.connect(SERVER, max_size=2**22) as ws:
        await ws.send(json.dumps({'type':'host_register'}))
        created=json.loads(await ws.recv()); code,password=created['code'],created['password']
        print('\n=== RATITOOLS REMOTE ===')
        print('Código:',code,'\nSenha:',password)
        print('Mantenha esta janela aberta. Ctrl+C encerra o compartilhamento.\n')
        pc=None; approved=False
        async for raw in ws:
            msg=json.loads(raw); kind=msg.get('type')
            if kind=='approval_request':
                print('\nSolicitação recebida para sua tela.')
                answer=await asyncio.to_thread(input,'Permitir visualização e controle remoto? [s/N]: ')
                approved=answer.strip().lower()=='s'
                await ws.send(json.dumps({'type':'approval','approved':approved}))
                if approved:
                    pc=RTCPeerConnection(); pc.addTrack(ScreenTrack())
                    @pc.on('datachannel')
                    def on_datachannel(channel):
                        @channel.on('message')
                        def on_message(data):
                            try:
                                cmd=json.loads(data)
                                if cmd['type']=='mouse_move': pyautogui.moveTo(int(cmd['x']*pyautogui.size().width),int(cmd['y']*pyautogui.size().height),_pause=False)
                                elif cmd['type']=='mouse_click': pyautogui.click(button='left')
                                elif cmd['type']=='key' and len(cmd.get('key',''))==1: pyautogui.write(cmd['key'])
                                elif cmd['type']=='key' and cmd.get('key') in ('Enter','Backspace','Tab','Escape','Delete','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Home','End'): pyautogui.press(cmd['key'].lower())
                            except Exception: pass
            elif kind=='offer' and approved and pc:
                await pc.setRemoteDescription(RTCSessionDescription(sdp=msg['description']['sdp'],type=msg['description']['type']))
                answer=await pc.createAnswer(); await pc.setLocalDescription(answer)
                await ws.send(json.dumps({'type':'answer','description':{'sdp':pc.localDescription.sdp,'type':pc.localDescription.type}}))
            elif kind=='ice' and approved and pc and msg.get('candidate'):
                c=msg['candidate']; raw=c.get('candidate','')
                if raw.startswith('candidate:'):
                    candidate=candidate_from_sdp(raw[len('candidate:'):]); candidate.sdpMid=c.get('sdpMid'); candidate.sdpMLineIndex=c.get('sdpMLineIndex')
                    await pc.addIceCandidate(candidate)
            elif kind=='session_closed':
                approved=False
                if pc: await pc.close(); pc=None
                print('Sessão encerrada pelo visitante.')
        if pc: await pc.close()

if __name__=='__main__':
    try: asyncio.run(run())
    except KeyboardInterrupt: print('\nCompartilhamento encerrado.')
