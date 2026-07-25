export const API = '';

export const CATS = [
  {
    "id": "页面编辑"
  },
  {
    "id": "水印标记"
  },
  {
    "id": "安全保护"
  },
  {
    "id": "格式转换"
  },
  {
    "id": "压缩修复"
  },
  {
    "id": "提取分析"
  },
  {
    "id": "效率工具"
  }
];

export const CAT_ORDER = CATS.map(category => category.id);

export const TOOLS = [
  {
    "id": "merge",
    "prefix": "general",
    "name": "合并 PDF",
    "desc": "多个PDF合并为一个",
    "icon": "",
    "cat": "页面编辑",
    "ep": "merge-pdfs",
    "multi": true,
    "c": 0
  },
  {
    "id": "split",
    "prefix": "general",
    "name": "拆分 PDF",
    "desc": "按页数拆分",
    "icon": "",
    "cat": "页面编辑",
    "ep": "split-pages",
    "p": [
      {
        "n": "pageNumbers",
        "l": "页数",
        "t": "text",
        "d": "all"
      }
    ],
    "c": 0
  },
  {
    "id": "rotate",
    "prefix": "general",
    "name": "旋转 PDF",
    "desc": "按 90° / 180° / 270° 旋转",
    "icon": "",
    "cat": "页面编辑",
    "ep": "rotate-pdf",
    "p": [
      {
        "n": "angle",
        "l": "角度",
        "t": "select",
        "o": [
          "90",
          "180",
          "270"
        ],
        "d": "90"
      }
    ],
    "c": 0
  },
  {
    "id": "crop",
    "prefix": "general",
    "name": "裁剪 PDF",
    "desc": "精确裁剪页边距",
    "icon": "",
    "cat": "页面编辑",
    "ep": "crop",
    "p": [
      {
        "n": "x",
        "l": "左边距",
        "t": "number",
        "d": "0"
      },
      {
        "n": "y",
        "l": "上边距",
        "t": "number",
        "d": "0"
      },
      {
        "n": "width",
        "l": "宽度",
        "t": "number",
        "d": "595"
      },
      {
        "n": "height",
        "l": "高度",
        "t": "number",
        "d": "842"
      }
    ],
    "c": 0
  },
  {
    "id": "removePages",
    "prefix": "general",
    "name": "删除页面",
    "desc": "按页码删除",
    "icon": "",
    "cat": "页面编辑",
    "ep": "remove-pages",
    "p": [
      {
        "n": "pageNumbers",
        "l": "删除页",
        "t": "text",
        "d": ""
      }
    ],
    "c": 0
  },
  {
    "id": "extractPages",
    "prefix": "general",
    "name": "提取页面",
    "desc": "保留指定页面",
    "icon": "",
    "cat": "页面编辑",
    "ep": "extract-pages",
    "p": [
      {
        "n": "pageNumbers",
        "l": "保留页",
        "t": "text",
        "d": ""
      }
    ],
    "c": 0
  },
  { "id": "reorderPages", "prefix": "misc", "name": "整理页面", "desc": "拖拽式重排并插入空白页", "icon": "", "cat": "页面编辑", "ep": "reorder-pages", "c": 0 },
  {
    "id": "bookmarks",
    "prefix": "bookmarks",
    "name": "书签工作台",
    "desc": "编辑、导入与导出导航书签",
    "icon": "",
    "cat": "页面编辑",
    "ep": "inspect",
    "c": 0
  },
  {
    "id": "watermark",
    "prefix": "security",
    "name": "添加水印",
    "desc": "添加文字水印",
    "icon": "",
    "cat": "水印标记",
    "ep": "add-watermark",
    "p": [
      {
        "n": "watermarkText",
        "l": "水印文字",
        "t": "text",
        "d": "机密文件"
      },
      {
        "n": "fontSize",
        "l": "字号",
        "t": "number",
        "d": "40"
      },
      {
        "n": "opacity",
        "l": "透明度",
        "t": "number",
        "d": "0.3"
      },
      {
        "n": "customColor",
        "l": "颜色",
        "t": "color",
        "d": "#ff0000"
      }
    ],
    "c": 1
  },
  {
    "id": "addPageNumbers",
    "prefix": "misc",
    "name": "添加页码",
    "desc": "自动添加页码",
    "icon": "",
    "cat": "水印标记",
    "ep": "add-page-numbers",
    "p": [
      {
        "n": "startNumber",
        "l": "起始页码",
        "t": "number",
        "d": "1"
      },
      {
        "n": "position",
        "l": "位置",
        "t": "select",
        "o": [
          "bottom",
          "top"
        ],
        "d": "bottom"
      }
    ],
    "c": 1
  },
  {
    "id": "encrypt",
    "prefix": "security",
    "name": "加密 PDF",
    "desc": "设置打开密码",
    "icon": "",
    "cat": "安全保护",
    "ep": "add-password",
    "p": [
      {
        "n": "password",
        "l": "密码",
        "t": "text",
        "d": ""
      }
    ],
    "c": 2
  },
  {
    "id": "decrypt",
    "prefix": "security",
    "name": "解密 PDF",
    "desc": "移除密码保护",
    "icon": "",
    "cat": "安全保护",
    "ep": "remove-password",
    "p": [
      {
        "n": "password",
        "l": "密码",
        "t": "text",
        "d": ""
      }
    ],
    "c": 2
  },
  {
    "id": "redact",
    "prefix": "security",
    "name": "涂抹修订",
    "desc": "涂黑敏感区域",
    "icon": "",
    "cat": "安全保护",
    "ep": "redact",
    "p": [
      {
        "n": "redactText",
        "l": "涂抹文字",
        "t": "text",
        "d": ""
      }
    ],
    "c": 2
  },
  {
    "id": "privacyClean",
    "prefix": "jobs",
    "name": "隐私清理",
    "desc": "扫描并移除隐藏信息",
    "icon": "",
    "cat": "安全保护",
    "ep": "privacy-clean",
    "async": true,
    "c": 2
  },
  {
    "id": "pdfToImages",
    "prefix": "convert",
    "name": "PDF转图片",
    "desc": "每页一张图片",
    "icon": "",
    "cat": "格式转换",
    "ep": "pdf/img",
    "p": [
      {
        "n": "imageFormat",
        "l": "格式",
        "t": "select",
        "o": [
          "png",
          "jpg",
          "webp"
        ],
        "d": "png"
      },
      {
        "n": "dpi",
        "l": "DPI",
        "t": "number",
        "d": "200"
      }
    ],
    "c": 3
  },
  {
    "id": "imagesToPdf",
    "prefix": "convert",
    "name": "图片转PDF",
    "desc": "多图合成PDF",
    "icon": "",
    "cat": "格式转换",
    "ep": "img/pdf",
    "multi": true,
    "c": 3
  },
  {
    "id": "officeToPdf",
    "prefix": "jobs",
    "name": "Office 高保真转 PDF",
    "desc": "LibreOffice 保留原始版式",
    "icon": "",
    "cat": "格式转换",
    "ep": "office-convert",
    "async": true,
    "c": 3
  },
  {
    "id": "pdfa",
    "prefix": "jobs",
    "name": "PDF/A 归档",
    "desc": "标准转换与 veraPDF 验证",
    "icon": "",
    "cat": "格式转换",
    "ep": "pdfa",
    "async": true,
    "c": 3
  },
  {
    "id": "pdfToWord",
    "prefix": "convert",
    "name": "PDF转Word",
    "desc": "提取文字并生成 Word",
    "icon": "",
    "cat": "格式转换",
    "ep": "pdf/word",
    "c": 3
  },
  {
    "id": "pdfToExcel",
    "prefix": "convert",
    "name": "PDF转Excel",
    "desc": "提取表格数据",
    "icon": "",
    "cat": "格式转换",
    "ep": "pdf/xlsx",
    "c": 3
  },
  {
    "id": "pdfToText",
    "prefix": "convert",
    "name": "PDF转纯文本",
    "desc": "提取全部文字",
    "icon": "",
    "cat": "格式转换",
    "ep": "pdf/text",
    "c": 3
  },
  {
    "id": "compress",
    "prefix": "misc",
    "name": "压缩 PDF",
    "desc": "质量守门智能压缩",
    "icon": "",
    "cat": "压缩修复",
    "ep": "compress-pdf",
    "c": 4
  },
  {
    "id": "repair",
    "prefix": "jobs",
    "name": "修复 PDF",
    "desc": "重建结构并清理损坏对象",
    "icon": "",
    "cat": "压缩修复",
    "ep": "repair",
    "async": true,
    "c": 4
  },
  {
    "id": "ocr",
    "prefix": "jobs",
    "name": "OCR 文字识别",
    "desc": "扫描件转可搜索 PDF",
    "icon": "",
    "cat": "提取分析",
    "ep": "ocr",
    "async": true,
    "c": 5
  },
  { "id": "scanEnhance", "prefix": "misc", "name": "扫描件增强", "desc": "去灰、增对比与黑白化", "icon": "", "cat": "提取分析", "ep": "enhance-scan", "c": 5 },
  { "id": "pdfLongImage", "prefix": "misc", "name": "PDF 转长图", "desc": "拼接页面为分享长图", "icon": "", "cat": "提取分析", "ep": "pdf-long-image", "c": 5 },
  {
    "id": "extractImages",
    "prefix": "misc",
    "name": "提取图片",
    "desc": "导出全部图片",
    "icon": "",
    "cat": "提取分析",
    "ep": "extract-images",
    "c": 5
  },
  {
    "id": "getInfo",
    "prefix": "security",
    "name": "PDF 信息",
    "desc": "查看文件属性",
    "icon": "",
    "cat": "提取分析",
    "ep": "get-info-on-pdf",
    "c": 5
  },
  {
    "id": "removeBlanks",
    "prefix": "misc",
    "name": "去空白页",
    "desc": "删除所有空白页",
    "icon": "",
    "cat": "效率工具",
    "ep": "remove-blanks",
    "c": 6
  }
];
