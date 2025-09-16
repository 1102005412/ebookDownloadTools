from TextDownloader import MyHTMLParser
import os
from types import SimpleNamespace

def chm_html_parse():
    inputPath="chm\H小说"
    #inputPath="test"
    outfile = "H小说.txt"
    titleElement='title'
    titleAttributes=None
    textElement='div'
    textAttributes=[{"align":"center"}]
    nextElement='a'
    nextString=['下一页','下一章']

    parser = MyHTMLParser(titleElement,titleAttributes,textElement,textAttributes,nextElement,nextString)
    output = open(outfile,"wt",encoding="utf-8")
    filelist = os.listdir(inputPath)
    for file in filelist:
        if file.endswith(".htm"):
            with  open(os.path.join(inputPath,file),"rb") as inputf:
                print("file:",file)
                res = SimpleNamespace()
                res.headers = None
                res.content = inputf.read()
                res.content = res.content.replace(b"<tdwidth=",b"<td width=")
                with open("temp.txt","wb") as temp:
                    temp.write(res.content)
                parser.parse(res,output)

def chm_text_get_title(filename,text,output,header_prefix):
    name = filename.split('/')
    name = name[len(name) - 1]
    name = name.split('.')[0]
    startflag = "name='%s'>" % name
    endflag = "</b>"
    startpos = text.find(startflag)
    if startpos != -1:
        endpos = text.find(endflag,startpos + len(startflag))
        if endpos != -1:
            title = text[startpos + len(startflag):endpos]
            if header_prefix and len(header_prefix) >= int(name[:1]):
                title = header_prefix[int(name[:1]) - 1] + title
            print("title",title)
            output.write(title + "\n\n")
            return text[endpos:]
    return text

def chm_text_get_text(text,output):
    startflag = "('"
    endflag = "')"
    startpos = text.find(startflag)
    endpos = text.rfind(endflag)
    if startpos == -1 or endpos == -1:
        print("get text failed")
        exit()
    text = text[startpos + len(startflag): endpos]
    text = text.replace("<p>","\n")
    output.write(text + "\n\n\n")

def chm_text_parse(inputPath,output,header_prefix = None):
    filelist = os.listdir(inputPath)
    for file in filelist:
        if file.endswith(".txt"):
            with  open(os.path.join(inputPath,file),"rt",encoding='GB18030') as inputf:
                text = inputf.read()
                print("file:",file)
                text = chm_text_get_title(file,text,output,header_prefix)
                chm_text_get_text(text,output)

if __name__ == "__main__":
    inputPath="chm/我的美女后宫/txt"
    outfile = "我的美女后宫.txt"
    output = open(outfile,"wt",encoding="utf-8")
    chm_text_parse(inputPath,output)
