from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from model.factory import embed_model
from utils.config_handler import chroma_conf
from utils.file_handler import listdir_with_allowed_type, pdf_loader, txt_loader, csv_loader
from utils.path_tools import get_abs_path


class VectorStore:
    def __init__(self):
        self.vectors =Chroma(
            collection_name=chroma_conf["collection_name"],
            persist_directory=chroma_conf["persist_directory"],
            embedding_function=embed_model
        )
        self.spliter = RecursiveCharacterTextSplitter(
            chunk_size=chroma_conf["chunk_size"],
            chunk_overlap=chroma_conf["chunk_overlap"],
            separators=chroma_conf["separators"],
            length_function=len
        )


    def get_retriever(self):
        return self.vectors.as_retriever(search_kwargs={"k": chroma_conf["k"]})

    def load_documents(self):
        allowed_file_paths=listdir_with_allowed_type(
            get_abs_path(chroma_conf["data_path"]),
            tuple(chroma_conf["allow_knowledge_file_type"]))

        def load_file_dos(read_path:str):
            if read_path.endswith("pdf"):
               return pdf_loader(read_path)
            elif read_path.endswith("txt"):
               return txt_loader(read_path)
            elif read_path.endswith("csv"):
               return csv_loader(read_path)
            else:
               return []

        for path in allowed_file_paths:
            documents:list[Document] = load_file_dos(path)
            texts:list[Document] = self.spliter.split_documents(documents)
            if not texts:
                continue
            self.vectors.add_documents(texts)
            print(f"[加载知识库] {path} 内容加载成功")


if __name__ == '__main__':
        store = VectorStore ()
        store.load_documents()
        retriever = store.get_retriever()
        res = retriever.invoke("如何设置椭圆机的运动时长？")
        for r in res:
            print(r.page_content)







