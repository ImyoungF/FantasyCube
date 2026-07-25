const TOOL_PATHS = {
  "merge": "M4 8h7v8H4z M13 8h7v8h-7z M8 16v4h8v-4",
  "split": "M12 4v7 M7 14l5-5 5 5 M8 16v4 M16 16v4",
  "rotate": "M12 4a8 8 0 110 16 8 8 0 010-16 M12 8v4l3 2",
  "crop": "M6 6h12v12 M6 6l3-3 M18 18l-3 3",
  "rearrange": "M5 7h14 M5 12h10 M5 17h8",
  "removePages": "M6 4h12v16H6z M9 2v4 M15 2v4 M10 10h4",
  "scale": "M11 4a7 7 0 100 14 7 7 0 000-14 M16 16l4 4 M11 8v6 M8 11h6",
  "multiLayout": "M5 5h6v6H5z M13 5h6v6h-6z M5 13h6v6H5z M13 13h6v6h-6z",
  "booklet": "M6 4h8l4 4v12H6z M10 4v4h4 M8 10h4 M8 13h6 M8 16h3",
  "overlay": "M4 4h10v10H4z M10 10h10v10H10z",
  "singlePage": "M8 2v20 M4 6h16v12H4z",
  "watermark": "M12 3l8 6-8 6-8-6z M8 15l-2 3h12l-2-3",
  "stamp": "M12 2a5 5 0 015 5v2a5 5 0 01-10 0V7a5 5 0 015-5 M7 12h10v8a2 2 0 01-2 2H9a2 2 0 01-2-2z",
  "pageNums": "M5 6h3v3H5z M5 11h3v3H5z M5 16h3v3H5z M11 7h8 M11 12h8 M11 17h8",
  "addImage": "M4 5h16v14H4z M8 12l4-4 4 4 M6 16l4-3 4 3 M7 9a1 1 0 100-2 1 1 0 000 2",
  "encrypt": "M12 3a4 4 0 014 4v2a3 3 0 013 3v5a3 3 0 01-3 3H8a3 3 0 01-3-3v-5a3 3 0 013-3V7a4 4 0 014-4 M12 14v2",
  "decrypt": "M12 3a4 4 0 014 4v2a3 3 0 013 3v5a3 3 0 01-3 3H8a3 3 0 01-3-3v-5a3 3 0 013-3V7a4 4 0 014-4 M12 13l2 2-2 2",
  "redact": "M4 4h16v16H4z M7 11l10-6 M17 11L7 5",
  "autoRedact": "M12 2l8 4v5a8 8 0 01-8 9 8 8 0 01-8-9V6z M8 12l3 3 5-5",
  "sanitize": "M8 4l2-2 2 2 2-2 2 2 2-2v16a2 2 0 01-2 2H8a2 2 0 01-2-2z M10 10l4 4 M14 10l-4 4",
  "privacyClean": "M12 2l7 4v5c0 5-3 8-7 10-4-2-7-5-7-10V6z M8 12l3 3 5-6",
  "pdf2img": "M6 4h12v10H6z M9 16l3 4 3-4 M12 16v4",
  "img2pdf": "M4 5h16v10H4z M8 16l4 4 4-4 M12 15v5 M7 9a1 1 0 100 2 1 1 0 000-2",
  "office2pdf": "M5 4h9l5 5v11H5z M9 4v5h5 M8 12h8 M8 15h6 M8 18h4",
  "pdf2word": "M6 4h12v16H6z M10 9l1 4 1-2 1 2 1-4",
  "pdf2excel": "M6 4h12v16H6z M8 8h8 M8 12h8 M8 16h8 M8 8v8 M12 8v8 M16 8v8",
  "pdf2ppt": "M6 4h12v16H6z M9 9l3 5 3-5 M11 14v2",
  "pdf2html": "M6 4h12v16H6z M8 8l-2 4 2 4 M12 8l2 4-2 4 M15 10h2 M8 18h8",
  "pdf2text": "M6 4h12v16H6z M8 8h8 M8 11h6 M8 14h7 M8 17h5",
  "pdf2md": "M6 4h12v16H6z M9 8l1-2 1 4 1-3 1 3",
  "pdf2csv": "M6 4h12v16H6z M9 8h-2l4 3-4 3h2 M14 12h2v4h-2",
  "pdf2xml": "M6 4h12v16H6z M8 9l-2 3 2 3 M12 8l2 3-2 3 M15 10l1-1 1 3-1 3-1-1",
  "pdf2pdfa": "M6 4h12v16H6z M8 12l3 4 5-6",
  "pdfa": "M6 4h12v16H6z M8 12l3 4 5-6 M9 8h6",
  "url2pdf": "M12 2a8 8 0 100 16 8 8 0 000-16 M2 10h20 M7 4a12 12 0 010 16 M17 4a12 12 0 010 16",
  "html2pdf": "M6 4l4-2 4 2 4-2v16l-4-2-4 2-4-2z M9 11l2-3 2 3 M10 14h4",
  "md2pdf": "M6 4l3-2 3 4 3-4 3 2v16l-3 2-3-4-3 4-3-2z",
  "compress": "M6 6l4-3 4 3 M6 18l4 3 4-3 M8 11h8 M10 8v6 M14 8v6",
  "repair": "M14 3l3 3-9 9-3-1-1-3 9-9 M6 17l-3 3 M18 5l-3-3",
  "flatten": "M4 8l2-2h12l2 2 M4 16l2 2h12l2-2 M8 5v14 M16 5v14",
  "decompress": "M6 12l4 3 4-3 M6 12l4-3 4 3 M8 8h8 M10 11v4 M14 11v4",
  "ocr": "M12 4a4 4 0 014 4 4 4 0 01-4 4 4 4 0 01-4-4 4 4 0 014-4 M4 18l4-3 4 3 4-3 4 3v2H4z M12 10v8",
  "extractImgs": "M4 5h16v10H4z M10 16l2 3 2-3 M12 16v4 M7 8a1 1 0 100 2 1 1 0 000-2 M7 8l4 3-4 3",
  "extractPages": "M6 4h12v16H6z M9 2v4 M15 2v4 M10 11l2-2 2 2 M12 9v6",
  "bookmarks": "M7 3h10v18l-5-3-5 3z M9 7h6 M9 10h5",
  "reorderPages": "M7 5h10 M7 12h10 M7 19h10 M5 3v4 M5 10v4 M5 17v4",
  "scanEnhance": "M4 6h16v12H4z M8 10h8 M8 14h5 M6 3v3 M18 3v3",
  "pdfLongImage": "M7 3h10v18H7z M10 7h4 M10 11h4 M10 15h4",
  "metadata": "M6 4h12v16H6z M8 9l2 5 1-3 1 3 2-5",
  "getInfo": "M12 2a10 10 0 100 20 10 10 0 000-20 M12 7v1 M12 11v5 M11 11h2",
  "replaceColor": "M12 2a8 8 0 100 16 8 8 0 000-16 M12 6a4 4 0 100 8 4 4 0 000-8",
  "scanner": "M3 7h3V5h12v2h3v12H3z M7 10h10 M7 13h8 M7 16h6",
  "removeImgs": "M4 5h16v10H4z M14 16l-2 3-2-3 M12 16v4 M20 4l-16 16",
  "autoRename": "M17 3l3 3-11 11-3-1-1-3z M9 19l-3 3 M20 6l-3-3",
  "autoSplit": "M9 5l3-3 3 3 M9 12l3 3 3-3 M9 19l3 3 3-3",
  "removeBlanks": "M6 4h12v16H6z M3 2l18 18",
  "addPageNumbers": "M5 6h3v3H5z M5 11h3v3H5z M5 16h3v3H5z M11 7h8 M11 12h8 M11 17h8",
  "pdfToImages": "M6 4h12v10H6z M9 16l3 4 3-4 M12 16v4",
  "imagesToPdf": "M4 5h16v10H4z M8 16l4 4 4-4 M12 15v5 M7 9a1 1 0 100 2 1 1 0 000-2",
  "officeToPdf": "M5 4h9l5 5v11H5z M9 4v5h5 M8 12h8 M8 15h6 M8 18h4",
  "pdfToWord": "M6 4h12v16H6z M10 9l1 4 1-2 1 2 1-4",
  "pdfToExcel": "M6 4h12v16H6z M8 8h8 M8 12h8 M8 16h8 M8 8v8 M12 8v8 M16 8v8",
  "pdfToText": "M6 4h12v16H6z M8 8h8 M8 11h6 M8 14h7 M8 17h5",
  "extractImages": "M4 5h16v10H4z M10 16l2 3 2-3 M12 16v4 M7 8a1 1 0 100 2 1 1 0 000-2 M7 8l4 3-4 3"
};

const CATEGORY_PATHS = {
  "页面编辑": "M3 5h18v14H3z M7 9h10 M7 2v4 M17 2v4",
  "水印标记": "M12 3l8 6-8 6-8-6z M12 19v1",
  "安全保护": "M12 2l8 4v5a8 8 0 01-8 9 8 8 0 01-8-9V6z",
  "格式转换": "M7 7l5-5 5 5 M7 17l5 5 5-5 M12 2v20",
  "压缩修复": "M8 9l4-3 4 3 M12 6v12 M8 15l4 3 4-3",
  "提取分析": "M12 3a7 7 0 100 14 7 7 0 000-14 M16 16l4 4",
  "效率工具": "M13 2L3 14h7l-1 8 10-12h-7l1-8z"
};

export function ToolIcon({ id, size = 24, color = 'var(--ink)', strokeWidth = 1.5, ...props }) {
  const path = TOOL_PATHS[id] || TOOL_PATHS.getInfo;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" style={{ display: 'inline-block', verticalAlign: 'middle', flexShrink: 0 }} aria-hidden="true" {...props}>
      <path d={path} />
    </svg>
  );
}

export function CatIcon({ cat, size = 20, ...props }) {
  const path = CATEGORY_PATHS[cat] || CATEGORY_PATHS['页面编辑'];
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ display: 'inline-block', verticalAlign: 'middle' }} aria-hidden="true" {...props}>
      <path d={path} />
    </svg>
  );
}
