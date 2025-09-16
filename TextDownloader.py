import requests
import os
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
import time
import html
import re
import ast

tempFile = False
class TextDownloader:
    def __init__(self,startUrl,lastUrl,headers,parser,output):
        self.__startUrl = startUrl
        self.__lastUrl = lastUrl
        self.__headers = headers
        self.__parser = parser
        self.__output = output
        self.__timeout = 30
        self.__retry = 5

    def __request_Url(self,url):
        retry = 0
        while retry < self.__retry:
            if retry > 0:
                print("第%d次重试..." % retry)
            res = None
            try:
                res = requests.get(url,timeout=(self.__timeout,self.__timeout),headers=self.__headers)
                if res == None or res.status_code != 200:
                    print("get %s failed" % url)
                    retry = retry + 1
                    time.sleep(1)
                    continue
                return res
            except Exception as e:
                print(e)
                for v in res.request.headers:
                    print(v)
                retry = retry + 1
                time.sleep(1)
                continue
        return None

    def __get_real_next_url(self,lastUrl):
        url = self.__parser.get_next_url()
        if url == None or len(url) == 0 or url.startswith('http'):
            return url

        pos = url.rfind('/')
        while pos != -1:
            front = url[:pos]
            tail = url[pos:]

            new_pos = lastUrl.rfind(front)
            if new_pos != -1:
                return lastUrl[:new_pos] + url
            
            pos = url.rfind('/',pos)
        
        print("get_real_next_url failed!")
        return None
    
    def down(self):
        url = self.__startUrl
        while url and len(url):
            res = self.__request_Url(url)
            if res == None:
                print("下载中断：url:%s" % url)
                break

            if tempFile:
                with open("temp.txt","wb") as temp:
                    temp.write(res.content)

            self.__parser.parse(res,self.__output)
            
            if url == self.__lastUrl:
                print("下载完成! nex url:%s" % url)
                return None

            url = self.__get_real_next_url(url)
            print("next url:%s" % url)
        print("下载失败! nex url:%s" % url)

class MyHTMLParser:
    #普通html页面response的解析

    # titleElement titleAttributes 标题所在的Element名 和 Attributes值
    # textElement  textAttributes  正文所在的Element名 和 Attributes值
    # nextElement  nextString      下一页（章）url所在的Element名 和 文本内容
    def __init__(self,titleElement='h1',titleAttributes=None,textElement='div',
            textAttributes=[{"id":"content"}],nextElement='a',nextString=['下一页','下一章']):
        self.__nextUrl = ""
        self.__chapterNum = 0
        self.__titleElement = titleElement
        self.__titleAttributes = titleAttributes
        self.__textElement = textElement
        self.__textAttributes = textAttributes
        self.__nextElement = nextElement
        self.__nextString = nextString
        self.__textkey = ""

    def __get_chapter_title(self,bsoup,output):
        if self.__titleElement == None:
            return None
        element = bsoup.find(self.__titleElement,self.__titleAttributes)
        title = element.getText()
        title = title.strip('\r\n')
        self.__chapterNum = self.__chapterNum + 1
        print("head:(%d)%s" % (self.__chapterNum,title))
        if title and len(title):
            title = ("(%d)" % self.__chapterNum) + title + "\n\n" 
            output.write(title)

    def __get_element_data(self,element,output):
        text = element.text
        if text and len(text.lstrip('\r\n')):
            text = text.lstrip('\r\n')
            if text.endswith('\n') == False:
                text = text + '\n'
            output.write(text)

        for var in element:
            self.__get_element_data(var,output)

        text = element.tail
        if text and len(text.lstrip('\r\n')):
            text = text.lstrip('\r\n')
            if text.endswith('\n') == False:
                text = text + '\n'
            output.write(text)

    def __get_chapter_text(self,bsoup,output):
        elements = None
        if len(self.__textkey) == 0:
            for var in self.__textAttributes:
                elements = bsoup.find_all(self.__textElement, var)
                if len(elements):
                    self.__textkey = var
                    break
        else:
            elements = bsoup.find_all(self.__textElement, self.__textkey)

        for element in elements:
            root = ET.fromstring(str(element))
            self.__get_element_data(root,output)
        output.write("\n\n\n")

    def __get_next_url(self,bsoup):
        for var in self.__nextString:
            element = bsoup.find(self.__nextElement, string = var)
            if element and element['href'] and len(element['href']):
                self.__nextUrl = element['href']
                break

    def __parse_html_page_data(self,htmlData,output):
        # from_encoding 这个好像是BeautifulSoup 默认的解析出错了才会使用这个参数
        bsoup = BeautifulSoup(htmlData,'html.parser',from_encoding='gb18030')
        self.__get_chapter_title(bsoup,output)
        self.__get_chapter_text(bsoup,output)
        self.__get_next_url(bsoup)
        
    def get_next_url(self):
        if self.__nextUrl and len(self.__nextUrl):
            return self.__nextUrl
        else:
            return None

    def parse(self,response,output):
        charset = None
        htmlData = None
        if response.headers != None:
            content_type = response.headers.get('Content-Type')
            if ' charset=' in content_type:
                charset = content_type.split(' charset=')[1]
        if charset and len(charset):
            htmlData = response.content.decode(charset,'ignore').encode(charset)
        else:
            htmlData = response.content
        self.__nextUrl = ""
        self.__parse_html_page_data(htmlData,output)

class MyJSDataParser:
    #爱策书屋 js *.dat 
    #歌祖书库 js *.read
    # 等文件内容专用解析器
    @staticmethod
    def support_domain(url):
        domainList = [".aicesw.",".gezu6.",".ziziyd.",".mulanxs.",".waxuzw."]
        for domain in domainList:
            if domain in url:
                return True
        return False

    def __has_title(self,root):
        return 'name' in root

    def __get_chapter_title(self,root,output):
        #name = root['name'].replace(' ',r"\\x" + format("%02x") % ord(' '))
        #name = name.replace('\t',r"\\x" + format("%02x") % ord('\t'))
        #title = bytes.fromhex(name.replace(r'\\x','')).decode()
        if self.__has_title(root) == False:
            return None

        title = root['name']
        print("title:",title)
        if title and len(title):
            title = title + "\n\n" 
            output.write(title)

    def __get_chapter_text(self,root,output):
        content = root['content']

        for var in root['replace']:
            content = content.replace(root['replace'][var],var)

        #content = content.replace("\\r",'').replace("\\n",'\n')
        content = html.unescape(content)
        output.write(content)

        if self.__has_title(root) == False:
            return None
        output.write("\n\n\n")

    def __get_next_url(self,lastUrl):
        pos = lastUrl.rfind('/')
        if pos != -1:
            front = lastUrl[:pos]
            tail = lastUrl[pos:]
            match = re.search(r"\d+",tail[::-1])
            if match :
                number = match.group()[::-1]
                lastnumber = int(number) + 1
                pos = tail.rfind(number)
                tail = tail[:pos] + format("%d" % lastnumber) + tail[pos + len(number):]
                self.__nextUrl = front + tail
                return None

        print("get_real_next_url failed!")
        return None


    def get_next_url(self):
        if self.__nextUrl and len(self.__nextUrl):
            return self.__nextUrl
        else:
            return None

    def parse(self,response,output):
        text = response.text
        pos = text.find('(')
        if pos != -1:
            text = text[pos + 1:]
        
        pos = text.rfind(')')
        if pos != -1:
            text = text[ : pos]
        
        root = ast.literal_eval(text)

        self.__nextUrl = ""
        self.__get_chapter_title(root,output)
        self.__get_chapter_text(root,output)
        self.__get_next_url(response.url)

def downStart():
    startUrl = "https://k.aicesw.com/data/csource/ZJ1lrQD/a1c0i6k9d2i6b3/1043.dat"
    stopUrl =  "https://k.aicesw.com/data/csource/ZJ1lrQD/a1c0i6k9d2i6b3/1095.dat"
    outfile = "烂柯棋缘.txt"
    
    titleElement='strong'
    titleAttributes=None
    textElement='td'
    textAttributes=[{"id":"content"},{"class":"chapter"},{"class":"nr_nr"},{"class":"content"}]
    nextElement='a'
    nextString=['下一页','下一章']

    headers = {
        'User-Agent': 'python',
        'Accept': 'application/json',
        'Accept-Encoding': 'gzip, deflate',
        # 可以继续添加其他需要的头信息
    }
    
    parser = None
    if  MyJSDataParser.support_domain(startUrl):
        parser = MyJSDataParser()
    else:
        parser = MyHTMLParser(titleElement,titleAttributes,textElement,textAttributes,nextElement,nextString)
    
    output = open(outfile, "wt",encoding='utf-8')
    downloader = TextDownloader(startUrl,stopUrl,headers,parser,output)
    downloader.down()
    output.close()

if __name__ == "__main__":
    downStart()