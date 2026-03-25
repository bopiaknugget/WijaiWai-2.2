# Requirement :
    - Add a addional GSD plan to let the app have these feature.
 
# feature#1
    Implementation detail:
    -create another tab next to 'แก้ไขโครงงานวิจัย'
    -the template appear
    -the template has the template to let the user create content like choose choice 'สร้าง abstract' , 'สร้างงานวิจัยบทที่ 1' ... 'สร้างงานวิจัยบทที่ 5' 
    - the result wil appear below editor same as 'แก้ไขบทความ'
# feature#2
    - auto citation use document, cite the research content with document detatil in APA7 standard format (for ex [ <doc_name_that_user_attached>])  from storing knowledgebase.
    -Ask user and tell them the creation detail then let the user approve (like ปรับโครงสร้าง feature)
    -Remark: this is complex that must use prompt engineering compoud with creating UI, implement carefully
# feature#3
    - Add a button below text editor (center posittion) 'ตรวจงาน'.  
    - function : Expert advisor to check the content, the output are the result from assesing and scoring the content in editor(in researcher way), then provide recommendation, which part is good(use green color for representation), which part is need to edited (use red color for representation) and recommendation for enhance the content with reasons. Not too long result 
    - after providing result the button 'แก้ไขตามคำแนะนำ' will appear and the function is to change the content as result provided 
     -output is below editor area
     remark : this is very complex do it carefully and beware of overengineering
# feature#4 
Alls button are above title and in 1 row
    - import button : import document to content to editor (document type : docx, pdf, txt). 
    - export button : export document as DOCX file
    - Save and Saveas button : save the content as normal text with user input name in the case of save as and overwrite the file
    - Load button :load text in saved file to editor. 
 

