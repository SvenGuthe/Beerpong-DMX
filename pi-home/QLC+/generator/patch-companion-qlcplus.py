#!/usr/bin/env python3
"""Fix the Companion module massimo-callegari-qlcplus 1.1.0 (run with sudo, then restart companion).

The module resolves every request with the *next* websocket message and adds a new message listener per
request. With the bass-pump slider updates QLC+ broadcasts ~30 messages/s, so the function list it reads on
connect is usually a slider message (-> no Function variables, no button feedback). This patch:
  - registers one message listener and lets API requests wait for their own "QLC+API|<cmd>|" reply
  - reads the status of every function once after connecting (correct feedback after a restart)
"""
import shutil
import sys

M = sys.argv[1] if len(sys.argv) > 1 else \
    "/home/companion/.config/companion-nodejs/modules/massimo-callegari-qlcplus-1.1.0/main.js"
s = open(M).read()
if "this.off(\"update\",h)" in s:
    sys.exit("already patched")
shutil.copy2(M, M + ".orig")
R = [
    ('this.ws.on("close",(()=>{this.emit("status","connection closed"),this.emit("websocketClose")}))}',
     'this.ws.on("close",(()=>{this.emit("status","connection closed"),this.emit("websocketClose")})),'
     'this.ws.on("message",(e=>{this.emit("update",e)}))}'),
    ('send(e){return new Promise((async(t,r)=>{this.connectionOpen?this.ws.send(e,(e=>{e&&(this.emit("websocketError",e),r(e))})):'
     'this.once("websocketOpen",(()=>{this.ws.send(e,(e=>{e&&(this.emit("websocketError",e),r(e))}))})),'
     'this.ws.on("message",(e=>{this.emit("update",e),t(e)}))}))}',
     'send(e){return new Promise(((t,r)=>{const g=()=>this.ws.send(e,(x=>{x&&(this.emit("websocketError",x),r(x))}));'
     'const m=String(e).split("|");if(m[0]==="QLC+API"){const k=m[0]+"|"+m[1]+"|";let to;'
     'const h=d=>{if(d.toString().startsWith(k)){this.off("update",h),clearTimeout(to),t(d)}};'
     'this.on("update",h),to=setTimeout((()=>{this.off("update",h),t("")}),5e3)}else t("");'
     'this.connectionOpen?g():this.once("websocketOpen",g)}))}'),
    ('this.updateActions(),this.updateFeedbacks(),this.updateVariableDefinitions(),this.checkFeedbacks("function_state")}',
     'this.updateActions(),this.updateFeedbacks(),this.updateVariableDefinitions(),this.checkFeedbacks("function_state");'
     'for(const f of this.qlcplusObj.functions){const x=String(await this.sendCommand("QLC+API|getFunctionStatus|"+f.id)||"").split("|");'
     'x[2]&&(f.status=x[2],this.setVariableValues({["Function"+f.id]:x[2]}))}this.checkFeedbacks("functionState")}'),
]
for old, new in R:
    if s.count(old) != 1:
        sys.exit("module code differs from 1.1.0, not patched")
    s = s.replace(old, new)
open(M, "w").write(s)
print("patched", M)
