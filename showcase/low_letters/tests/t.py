import sys; from tool import *; import tool
name,arg,work=sys.argv[1:4]; ok,t=check(name,{},work,arg if arg!="-" else None); print("OK" if ok else "NOT OK",t)
