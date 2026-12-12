"""One isolated official-SDK request. Credentials stay in the local SDK."""
import json,sys
from .model import Model

def main():
    request=json.load(sys.stdin);model=Model('codex',request['model'])
    try:
        kwargs={'instructions':request['instructions']} if request.get('instructions') else {}
        decision,usage=model.decide(request['history'],request['tools'],**kwargs)
        print(json.dumps({'decision':decision,'usage':usage,'model':model.model}))
    finally:model.close()
if __name__=='__main__':main()
