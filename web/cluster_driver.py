"""Scoped Kubernetes operations for catalog incidents from the web runner."""
import re
from oncall.sregym_driver import main
from oncall.tools import SREGym


class ClusterTools(SREGym):
    resources = {"pods","deployments","services","endpoints","events","jobs","cronjobs",
                 "networkpolicies","limitranges","persistentvolumeclaims","statefulsets","replicasets"}

    def specs(self):
        return {**super().specs(),"kubectl":"args supported: [get, RESOURCE] for namespaced resource tables; [rollout,restart,deployment/NAME] or [rollout,undo,deployment/NAME]; [traffic-policy-cluster, SERVICE] to enable cross-node endpoints. namespace must belong to this incident."}

    def kubectl(self, args, namespace):
        if not isinstance(args,list) or not all(isinstance(x,str) for x in args):
            raise ValueError("Invalid operation")
        if len(args) in (2,4) and args[0]=="get" and args[1] in self.resources and (len(args)==2 or args[2:]==["-o","yaml"]):
            return super().kubectl(args[:2],namespace)
        if args[:1]==["get"] and args[1:2]==["configmaps"]:
            return {"stdout":"Configuration values are outside the web tool scope."}
        if len(args)==3 and args[0]=="rollout" and args[1] in ("restart","undo") and re.fullmatch(r"deployment/[a-z0-9][a-z0-9.-]{0,251}",args[2]):
            return super().kubectl(args,namespace)
        if len(args)==2 and args[0]=="traffic-policy-cluster" and re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,251}",args[1]):
            return super().kubectl(["patch","service",args[1],"--type","merge","-p",'{"spec":{"internalTrafficPolicy":"Cluster"}}'],namespace)
        raise ValueError("Operation outside the web tool scope")


if __name__=="__main__":
    from web.harness import APIModel
    import os
    main(tools_class=ClusterTools, model_factory=lambda: APIModel(os.environ["OPENAI_API_KEY"],os.environ["AGENT_MODEL_ID"],endpoint=os.environ["OPENAI_BASE_URL"]))
