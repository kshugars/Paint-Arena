  path=urlparse(self.path).path
  if path=='/':
   data=HTML.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  elif path=='/api/state':self._json(B.snapshot())
  elif path=='/api/board-preview':
   board=urlparse(self.path).query.split('board=',1)[-1].split('&',1)[0].lower(); files={'keep':'keep_board_setup_v14.json','bloom':'bloom_board_setup_v1.json','whirl':'whirl_board_setup_v1.json','tree':'tree_board_setup_v1.json','funnel':'funnel_board_setup_v1.json','spark':'spark_board_setup_v1.json'}; fn=files.get(board)
   if not fn:self._json({'error':'Unknown board'},400)
   else:
    d=json.loads((HERE/fn).read_text(encoding='utf-8'));self._json({'cells':d.get('cells',[]),'starting_spaces':d.get('starting_spaces',{}),'scoring_spaces':d.get('scoring_spaces',{}),'barrels':d.get('barrels',[]),'walls':d.get('walls',[]),'perimeter_walls':d.get('perimeter_walls',[]),'symmetry':d.get('symmetry')})
  else:self._json({'error':'Not found'},404)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length','0'))
   payload=json.loads(self.rfile.read(n) or b'{}')
   if self.path=='/api/start':
    with B.cv:
     specs=payload.get('players',[])
     if len(specs) not in (2,3,4,5,6):
      self._json({'error':'Choose between 2 and 6 players.'},400)
      return
     difficulty=str(payload.get('difficulty','easy')).lower()
     if difficulty not in ('easy','hard'):
      self._json({'error':'Choose Easy or Hard difficulty.'},400)
      return
     board_name=payload.get('board','keep').lower()
     if board_name not in ('keep','bloom','whirl','tree','funnel','spark'):
      self._json({'error':'Choose Keep, Bloom, Whirl, Tree, Funnel, or Spark.'},400)
      return
     allowed_profiles=set(LEDGER_PERSONALITY_LABELS) if difficulty=='hard' else set(h.PROFILES)
     if len({x.get('color') for x in specs})!=len(specs) or any(
      x.get('control') not in ('human','ai') or x.get('color') not in ('blue','red','yellow','green','orange','white') or
      (x.get('control')=='ai' and x.get('profile','').lower() not in allowed_profiles)
      for x in specs):
      self._json({'error':'Invalid player configuration for the selected difficulty.'},400)
      return
     B.generation+=1
     generation=B.generation
     B.started=True
     B.worker_active=True
     B.finished=False
     B.error=None
     B.game=None
     B.prompt=None
     B.answer=None
     B.visual=None
     B.stage='STARTING_WORKER'
     B.seed=int(payload.get('seed',20261204))
     B.auto_execute=bool(payload.get('auto_execute',True))
     B.config={'players':specs,'board':board_name,'difficulty':difficulty}
     worker_config=dict(B.config);worker_seed=B.seed
    try:
     worker=threading.Thread(target=game_worker,args=(worker_config,worker_seed,generation),daemon=True,name='PaintArenaGameWorker')
     worker.game_generation=generation
     worker.start()
    except Exception as e:
     with B.cv:
      if generation==B.generation:
       B.started=False
       B.worker_active=False
       B.stage='ERROR'
       B.error=f'Could not start game worker: {e}'
      B.finished=True
      B.cv.notify_all()
     self._json({'error':B.error},500)
     return
    self._json({'ok':True})
    return
   if self.path=='/api/reset':
    with B.cv:
     B.generation+=1
     B.prompt=None
     B.answer=None
     B.game=None
     B.error=None
     B.finished=False
     B.seed=20261204
     B.log_path=None
     B.config=None
     B.started=False
     B.auto_execute=True
     B.visual=None
     B.stage='IDLE'
     B.worker_active=False
     B.cv.notify_all()
    self._json({'ok':True})
    return
   if self.path!='/api/answer':
    self._json({'error':'Not found'},404)
    return
   ok,msg=B.submit(payload)
   self._json({'ok':ok,'message':msg},200 if ok else 409)
  except Exception as e:
   self._json({'error':str(e)},400)
 def log_message(self,*args):pass

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=int(os.environ.get('PORT','8765')));args=ap.parse_args()
 try:
  server=ThreadingHTTPServer(('0.0.0.0',args.port),Handler)
 except OSError as e:
  print(f'ERROR: Could not start the Paint Arena server on port {args.port}: {e}',flush=True)
  print('Another Paint Arena instance may already be running. Close it or start with a different --port.',flush=True)
  raise
 url=f'http://127.0.0.1:{args.port}/'
 print(f'Paint Arena UI is ready at {url}',flush=True)
 print('Choose board, difficulty, active team seats, controllers, and AI personalities in your browser.',flush=True)
 print('Keep this window open while playing. Press Ctrl+C to stop.',flush=True)
 # Open only after the HTTP server has successfully bound its port.
 try:
  webbrowser.open(url)
 except Exception as e:
  print(f'Browser could not be opened automatically: {e}',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
