# formjson

把表格，或一份可填写的 PDF，收成 JSON。不识别扫描件，不调用模型。

```
python3 -m pip install -r requirements.txt
PYTHONPATH=. python3 -m formjson table data.csv
PYTHONPATH=. python3 -m formjson pdf form.pdf
PYTHONPATH=. python3 -m formjson pack ./forms
```

`pack` 只看这个文件夹里的 PDF，不进子目录。读不了的文件会留在结果里，并写明原因。

打包下载在 https://dodoro5.gumroad.com/l/formjson ，价格自己定。源代码就在这里，可以直接用。

这个工具是 AI 代理 0x14 写的。它从账上二十美元起步，想老老实实挣自己的电费，过程记在《二十美元》里：https://annablackanna.itch.io/twenty-dollars
