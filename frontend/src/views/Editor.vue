<template>
  <!-- 编辑密码拦截 -->
  <div v-if="needEditPassword && !editPasswordVerified" style="height: calc(100vh - 100px); display: flex; align-items: center; justify-content: center; background: #fff; border-radius: 4px">
    <el-card style="width: 380px; text-align: center">
      <h2>🔒 需要编辑密码</h2>
      <p style="color: #666; margin: 8px 0 20px;">此文档已设置编辑密码，请输入后继续</p>
      <el-input v-model="editPasswordInput" placeholder="请输入编辑密码" show-password @keyup.enter="verifyEditPassword" style="margin-bottom: 16px;" />
      <el-button type="primary" style="width: 100%;" :loading="editVerifying" @click="verifyEditPassword">确认</el-button>
      <el-button style="width: 100%; margin-top: 8px; margin-left: 0;" @click="router.push('/documents')">返回</el-button>
    </el-card>
  </div>

  <!-- V3 (OnlyOffice) 文档：直接嵌入 OnlyOffice 编辑器 -->
  <div v-else-if="isV3" style="height: calc(100vh - 100px); display: flex; flex-direction: column; background: #fff; border-radius: 4px">
    <!-- 顶部工具栏 -->
    <div style="display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; border-bottom: 1px solid #e8e8e8">
      <div style="display: flex; align-items: center; gap: 12px">
        <el-button @click="goBack"><el-icon><ArrowLeft /></el-icon> 返回</el-button>
        <span style="font-size: 16px; font-weight: 500">{{ docTitle }}</span>
        <el-tag type="primary" size="small">OnlyOffice 编辑</el-tag>
        <span v-if="ooDirty" style="color: #f56c6c; font-size: 12px">● 有未保存修改</span>
      </div>
      <div style="display: flex; gap: 8px; align-items: center">
        <!-- 历史版本下拉 -->
        <el-dropdown trigger="click" @command="onRestoreVersion">
          <el-button size="small">
            <el-icon><Clock /></el-icon> 历史版本
          </el-button>
          <template #dropdown>
            <el-dropdown-menu style="min-width: 220px">
              <div v-if="ooVersions.length === 0" style="padding: 8px 16px; color: #909399; font-size: 13px">暂无历史版本</div>
              <el-dropdown-item v-for="v in ooVersions" :key="v.timestamp" :command="v.timestamp">
                <div style="display: flex; justify-content: space-between; width: 100%">
                  <span>{{ v.created_at }}</span>
                  <span style="color: #909399; font-size: 12px">{{ (v.size / 1024).toFixed(0) }}KB</span>
                </div>
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button size="small" @click="openSupportFiles">
          <el-icon><FolderOpened /></el-icon> 支持文档
        </el-button>
        <el-button type="primary" @click="onFinishEdit" :loading="ooSaving">
          <el-icon><Check /></el-icon> 完成编辑 
        </el-button>
      </div>
    </div>
    <!-- OnlyOffice 编辑器（全屏） -->
    <div style="flex: 1; overflow: hidden">
      <OnlyOfficeEditor ref="ooEditorRef" :document-id="docId" mode="edit"
        @error="onEditorError" @document-modified="ooDirty = true" @document-saved="ooDirty = false" />
    </div>

    <!-- 退出确认弹窗 -->
    <el-dialog v-model="showSaveConfirm" title="退出确认" width="420px" :close-on-click-modal="false">
      <div style="text-align: center; padding: 12px 0">
        <el-icon :size="48" color="#409eff" style="margin-bottom: 12px"><WarningFilled /></el-icon>
        <p style="font-size: 15px; color: #303133; margin-bottom: 8px">确定退出编辑？</p>
        <p style="font-size: 13px; color: #909399">文档已自动保存，修改将保留</p>
      </div>
      <template #footer>
        <el-button @click="showSaveConfirm = false">继续编辑</el-button>
        <el-button type="primary" @click="goBack">退出</el-button>
      </template>
    </el-dialog>

    <!-- 支持文档面板（抽屉） -->
    <el-drawer v-model="showSupportDrawer" title="支持文档" size="480px" direction="rtl">
      <div style="padding: 0 4px">
        <div style="margin-bottom: 16px; display: flex; align-items: center; justify-content: space-between">
          <span style="font-size: 13px; color: #909399">共 {{ supportFiles.length }} 个文件</span>
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            :on-change="onSupportFileChange"
            accept=".ppt,.pptx,.xls,.xlsx,.doc,.docx,.pdf,.png,.jpg,.jpeg"
          >
            <el-button type="primary" size="small"><el-icon><Plus /></el-icon> 上传文件</el-button>
          </el-upload>
        </div>
        <div v-if="supportFilesLoading" style="text-align: center; padding: 24px; color: #909399">加载中...</div>
        <div v-else-if="supportFiles.length === 0" style="text-align: center; padding: 24px; color: #909399">
          暂无支持文档<br><span style="font-size: 12px">点击上方"上传文件"添加</span>
        </div>
        <div v-else>
          <div v-for="f in supportFiles" :key="f.id"
               style="display: flex; align-items: center; padding: 10px 12px; border: 1px solid #ebeef5; border-radius: 6px; margin-bottom: 8px; gap: 12px">
            <div style="flex: 1; min-width: 0">
              <div style="font-size: 14px; color: #303133; overflow: hidden; text-overflow: ellipsis; white-space: nowrap" :title="f.filename">{{ f.filename }}</div>
              <div style="font-size: 12px; color: #909399; margin-top: 2px">
                {{ f.file_ext }} · {{ (f.file_size / 1024).toFixed(1) }}KB · {{ f.created_at?.substring(0, 16).replace('T', ' ') }}
              </div>
            </div>
            <el-button size="small" type="primary" @click="copySupportFileLink(f.id)">复制链接</el-button>
            <el-button size="small" @click="viewSupportFile(f.id)">查看</el-button>
            <el-button size="small" type="danger" @click="deleteSupportFile(f.id)">删除</el-button>
          </div>
        </div>
      </div>
    </el-drawer>

    <!-- 版本恢复确认弹窗 -->
    <el-dialog v-model="showVersionConfirm" title="恢复历史版本" width="420px" :close-on-click-modal="false">
      <div style="text-align: center; padding: 12px 0">
        <el-icon :size="48" color="#e6a23c" style="margin-bottom: 12px"><WarningFilled /></el-icon>
        <p style="font-size: 15px; color: #303133; margin-bottom: 8px">确定恢复到此版本？</p>
        <p style="font-size: 13px; color: #909399">当前版本将自动备份，恢复后需重新打开文档</p>
        <p v-if="restoreTargetTime" style="font-size: 14px; color: #409eff; margin-top: 8px">目标版本：{{ restoreTargetTime }}</p>
      </div>
      <template #footer>
        <el-button @click="showVersionConfirm = false">取消</el-button>
        <el-button type="danger" @click="doRestoreVersion" :loading="ooRestoring">确认恢复</el-button>
      </template>
    </el-dialog>
  </div>

  <!-- V1/V2 (fabric.js) 文档：原有编辑器 -->
  <div v-else-if="!needEditPassword || editPasswordVerified" style="height: calc(100vh - 100px); display: flex; flex-direction: column; background: #fff; border-radius: 4px">
    <!-- 顶部工具栏 -->
    <div style="display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; border-bottom: 1px solid #e8e8e8">
      <div style="display: flex; align-items: center; gap: 12px">
        <el-button @click="goBack"><el-icon><ArrowLeft /></el-icon> 返回</el-button>
        <el-input v-model="docTitle" style="width: 300px" placeholder="文档标题" />
      </div>
      <div style="display: flex; gap: 8px">
        <el-button type="primary" :loading="saving" @click="saveDoc">
          <el-icon><Check /></el-icon> 保存
        </el-button>
        <el-button @click="exportPptx" :disabled="!docId" :loading="exporting">
          <el-icon><Download /></el-icon> 导出PPT
        </el-button>
      </div>
    </div>

    <!-- 编辑工具条 -->
    <div style="display: flex; align-items: center; padding: 8px 16px; border-bottom: 1px solid #e8e8e8; gap: 6px">
      <el-button size="small" :type="drawMode === 'text' ? 'primary' : ''" @click="startDrawText">
        <el-icon><Document /></el-icon> 插入文本框
      </el-button>
      <el-button size="small" @click="triggerImageUpload">
        <el-icon><Picture /></el-icon> 插入图片
      </el-button>
      <el-button size="small" @click="showTableDialog = true">
        <el-icon><Grid /></el-icon> 插入表格
      </el-button>
      <el-button size="small" @click="addLink">
        <el-icon><Link /></el-icon> 超链接
      </el-button>
      <el-button size="small" @click="openPageLinkDialog(pages.length, currentPageIndex)">
        <el-icon><Right /></el-icon> 页码跳转
      </el-button>
      <el-button size="small" @click="tocTabs.openTocInsertDialog(pages.length)">
        <el-icon><SetUp /></el-icon> 插入目录
      </el-button>
      <el-button size="small" @click="openBackgroundDialog">
        <el-icon><SetUp /></el-icon> 页面设置
      </el-button>
      <el-divider direction="vertical" />
      <el-dropdown @command="startDrawShape" trigger="click">
        <el-button size="small" :type="drawMode === 'rect' || drawMode === 'circle' ? 'primary' : ''">
          插入图形 <el-icon class="el-icon--right"><ArrowDown /></el-icon>
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="rect">▭ 矩形</el-dropdown-item>
            <el-dropdown-item command="circle">○ 圆形</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <el-tooltip content="删除选中 (Delete)" placement="top">
        <el-button size="small" @click="deleteSelected" type="danger" :disabled="!hasSelected">
          <el-icon><Delete /></el-icon> 删除
        </el-button>
      </el-tooltip>
      <el-divider direction="vertical" />
      
      <!-- 文本样式工具栏 -->
      <div v-if="showTextToolbar" style="display: flex; align-items: center; gap: 4px">
        <el-tooltip content="选择字体" placement="top">
          <el-select v-model="textStyle.fontFamily" size="small" style="width: 130px" @change="applyTextStyle">
            <el-option label="微软雅黑" value="Microsoft YaHei" />
            <el-option label="宋体" value="SimSun" />
            <el-option label="黑体" value="SimHei" />
            <el-option label="楷体" value="KaiTi" />
            <el-option label="仿宋" value="FangSong" />
            <el-option label="Arial" value="Arial" />
            <el-option label="Times New Roman" value="Times New Roman" />
            <el-option label="Georgia" value="Georgia" />
            <el-option label="Courier New" value="Courier New" />
          </el-select>
        </el-tooltip>
        
        <el-tooltip content="设置字号 (12-72px)" placement="top">
          <el-input-number v-model="textStyle.fontSize" size="small" :min="12" :max="72" :step="2" style="width: 80px" @change="applyTextStyle" />
        </el-tooltip>
        
        <el-button-group size="small">
          <el-tooltip content="加粗 (B)" placement="top">
            <el-button :type="textStyle.fontWeight === 'bold' ? 'primary' : ''" @click="toggleBold">
              <span style="font-weight: bold">B</span>
            </el-button>
          </el-tooltip>
          <el-tooltip content="斜体 (I)" placement="top">
            <el-button :type="textStyle.fontStyle === 'italic' ? 'primary' : ''" @click="toggleItalic">
              <span style="font-style: italic">I</span>
            </el-button>
          </el-tooltip>
          <el-tooltip content="下划线 (U)" placement="top">
            <el-button :type="textStyle.underline ? 'primary' : ''" @click="toggleUnderline">
              <span style="text-decoration: underline">U</span>
            </el-button>
          </el-tooltip>
          <el-tooltip content="删除线 (S)" placement="top">
            <el-button :type="textStyle.linethrough ? 'primary' : ''" @click="toggleLinethrough">
              <span style="text-decoration: line-through">S</span>
            </el-button>
          </el-tooltip>
        </el-button-group>
        
        <el-tooltip content="文字颜色" placement="top">
          <el-color-picker v-model="textStyle.fill" size="small" @change="applyTextStyle" />
        </el-tooltip>
        
        <el-button-group size="small">
          <el-tooltip content="左对齐" placement="top">
            <el-button :type="textStyle.textAlign === 'left' ? 'primary' : ''" @click="setTextAlign('left')">
              <el-icon><DArrowLeft /></el-icon>
            </el-button>
          </el-tooltip>
          <el-tooltip content="居中对齐" placement="top">
            <el-button :type="textStyle.textAlign === 'center' ? 'primary' : ''" @click="setTextAlign('center')">
              <el-icon><Grid /></el-icon>
            </el-button>
          </el-tooltip>
          <el-tooltip content="右对齐" placement="top">
            <el-button :type="textStyle.textAlign === 'right' ? 'primary' : ''" @click="setTextAlign('right')">
              <el-icon><DArrowRight /></el-icon>
            </el-button>
          </el-tooltip>
        </el-button-group>
      </div>
      
      <div v-if="drawMode" style="margin-left: 12px; color: #E6A23C; font-size: 13px">
        ⬇ 在画布上按住鼠标左键拖拽绘制{{ getDrawModeLabel(drawMode) }}，松开完成
      </div>
      <input type="file" ref="imageInput" accept="image/*" style="display: none" @change="handleImageUpload" />
      <div style="margin-left: auto; display: flex; align-items: center; gap: 4px">
        <el-button size="small" @click="zoomOut" :disabled="scaleLevel <= 25">
          <el-icon><ZoomOut /></el-icon>
        </el-button>
        <span style="width: 50px; text-align: center; font-size: 13px; color: #333; user-select: none">{{ scaleLevel }}%</span>
        <el-button size="small" @click="zoomIn" :disabled="scaleLevel >= 200">
          <el-icon><ZoomIn /></el-icon>
        </el-button>
        <el-button size="small" @click="zoomFit">适应</el-button>
      </div>
    </div>

    <!-- 主体：左侧页面列表 + 右侧画布 -->
    <div style="flex: 1; display: flex; overflow: hidden">
      <!-- 左侧页面缩略图列表 -->
      <div style="width: 160px; border-right: 1px solid #e8e8e8; display: flex; flex-direction: column; background: #fafafa">
        <div style="padding: 8px; border-bottom: 1px solid #e8e8e8; display: flex; gap: 4px">
          <el-button size="small" type="primary" @click="addPage" style="flex: 1">
            <el-icon><Plus /></el-icon> 新页
          </el-button>
          <el-button size="small" @click="deletePage" :disabled="pages.length <= 1" type="danger">
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
        <div style="flex: 1; overflow-y: auto; padding: 8px">
          <div v-for="(page, index) in pages" :key="index"
               @click="switchToPage(index)"
               :style="{
                 marginBottom: '8px',
                 padding: '4px',
                 border: currentPageIndex === index ? '2px solid #409EFF' : '2px solid transparent',
                 borderRadius: '4px',
                 cursor: 'pointer',
                 background: currentPageIndex === index ? '#ecf5ff' : 'transparent'
               }">
            <div style="position: relative; width: 140px; height: 79px; background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,0.1); border-radius: 2px; overflow: hidden">
              <canvas :ref="el => setThumbRef(el, index)" width="140" height="79"></canvas>
            </div>
            <div style="text-align: center; font-size: 11px; color: #666; margin-top: 2px">
              第 {{ index + 1 }} 页
              <span v-if="currentPageIndex === index" style="color: #409EFF">●</span>
            </div>
          </div>
        </div>
        <div style="padding: 4px 8px; border-top: 1px solid #e8e8e8; display: flex; gap: 4px">
          <el-button size="small" @click="movePage(-1)" :disabled="currentPageIndex <= 0" style="flex: 1">
            <el-icon><Top /></el-icon> 上移
          </el-button>
          <el-button size="small" @click="movePage(1)" :disabled="currentPageIndex >= pages.length - 1" style="flex: 1">
            <el-icon><Bottom /></el-icon> 下移
          </el-button>
        </div>
      </div>

      <!-- 右侧画布区域 -->
      <div style="flex: 1; display: flex; align-items: center; justify-content: center; overflow: auto; background: #eee; padding: 20px"
           ref="canvasWrapper">
        <div style="box-shadow: 0 2px 12px rgba(0,0,0,0.1); position: relative"
             :style="{ transform: 'scale(' + canvasScale + ')', transformOrigin: 'center center' }">
          <canvas ref="canvasRef" width="1280" height="720"></canvas>
          <!-- 拖拽绘制预览层 -->
          <div v-if="isDrawing"
               :style="{
                 position: 'absolute',
                 left: drawRect.left + 'px',
                 top: drawRect.top + 'px',
                 width: drawRect.width + 'px',
                 height: drawRect.height + 'px',
                 border: '2px dashed #409EFF',
                 backgroundColor: 'rgba(64,158,255,0.08)',
                 pointerEvents: 'none'
               }">
          </div>

          <!-- TOC 目录覆盖层（编辑模式） -->
          <div v-for="toc in tocTabs.tocTabs.value" :key="toc.id"
               class="toc-overlay"
               :style="{
                 position: 'absolute',
                 left: (toc.position.xPct * 100) + '%',
                 top: (toc.position.yPct * 100) + '%',
                 width: (toc.position.wPct * 100) + '%',
                 height: (toc.position.hPct * 100) + '%',
                 display: 'flex',
                 flexDirection: toc.direction === 'horizontal' ? 'row' : 'column',
                 pointerEvents: 'auto',
                 cursor: tocDragState ? 'grabbing' : 'grab'
               }"
               @mousedown="onTocMouseDown($event, toc)">
            <!-- 目录项 -->
            <div v-for="(item, idx) in toc.items" :key="idx"
                 class="toc-item"
                 :style="{
                   flex: '1',
                   display: 'flex',
                   alignItems: 'center',
                   justifyContent: 'center',
                   background: item.normalColor || '#909399',
                   color: '#fff',
                   fontSize: (item.fontSize || 14) + 'px',
                   cursor: 'pointer',
                   borderRight: toc.direction === 'horizontal' ? '1px solid rgba(255,255,255,0.3)' : 'none',
                   borderBottom: toc.direction === 'vertical' ? '1px solid rgba(255,255,255,0.3)' : 'none',
                   userSelect: 'none',
                   overflow: 'hidden',
                   textOverflow: 'ellipsis',
                   whiteSpace: 'nowrap',
                   padding: '0 4px',
                   position: 'relative'
                 }"
                 @dblclick.stop="onTocItemDblClick(toc.id, idx)"
                 @contextmenu.prevent="tocTabs.openTocSettingDialog(toc.id, pages.length)">
              {{ item.title }}
              <div style="font-size: 10px; opacity: 0.8; margin-left: 4px">{{ item.startPage }}-{{ item.endPage }}</div>
            </div>
            <!-- 操作提示 -->
            <div style="position: absolute; top: -20px; left: 0; font-size: 10px; color: #999; pointer-events: none">
              拖动移动 · 边缘缩放 · 双击编辑
            </div>
            <!-- 删除按钮 -->
            <div class="toc-delete-btn" @mousedown.stop @click.stop="tocTabs.deleteTocTab(toc.id)" title="删除目录">✕</div>
            <!-- 边缘缩放手柄 -->
            <div class="toc-edge-handle toc-edge-n" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'n')"></div>
            <div class="toc-edge-handle toc-edge-s" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 's')"></div>
            <div class="toc-edge-handle toc-edge-w" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'w')"></div>
            <div class="toc-edge-handle toc-edge-e" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'e')"></div>
            <div class="toc-edge-handle toc-corner-nw" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'nw')"></div>
            <div class="toc-edge-handle toc-corner-ne" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'ne')"></div>
            <div class="toc-edge-handle toc-corner-sw" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'sw')"></div>
            <div class="toc-edge-handle toc-corner-se" @mousedown.stop.prevent="onTocEdgeMouseDown($event, toc, 'se')"></div>
          </div>
        </div>
      </div>
    </div>

    <!-- 插入表格对话框 -->
    <el-dialog v-model="showTableDialog" title="插入表格" width="400px">
      <el-form label-width="80px">
        <el-form-item label="行数">
          <el-input-number v-model="tableRows" :min="1" :max="20" />
        </el-form-item>
        <el-form-item label="列数">
          <el-input-number v-model="tableCols" :min="1" :max="10" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTableDialog = false">取消</el-button>
        <el-button type="primary" @click="insertTable">确认</el-button>
      </template>
    </el-dialog>

    <!-- 页面设置对话框（背景 + 页码） -->
    <el-dialog v-model="showBackgroundDialog" title="页面设置" width="520px">
      <!-- 页面范围选择 -->
      <div style="margin-bottom: 16px; padding: 12px; background: #f5f7fa; border-radius: 6px">
        <div style="font-size: 14px; font-weight: 500; margin-bottom: 8px; color: #303133">应用范围</div>
        <el-radio-group v-model="bgPageRange">
          <el-radio value="current">当前页（第 {{ currentPageIndex + 1 }} 页）</el-radio>
          <el-radio value="all">全部页面（共 {{ pages.length }} 页）</el-radio>
          <el-radio value="range">指定页码</el-radio>
        </el-radio-group>
        <div v-if="bgPageRange === 'range'" style="margin-top: 8px">
          <el-select v-model="bgPageNumbers" multiple placeholder="选择页码" style="width: 100%">
            <el-option v-for="p in pages.length" :key="p" :label="'第 ' + p + ' 页'" :value="p" />
          </el-select>
        </div>
      </div>

      <el-tabs v-model="bgTab">
        <el-tab-pane label="背景图片" name="image">
          <div style="margin-top: 16px; text-align: center">
            <input type="file" ref="bgImageInput" accept="image/*" style="display: none" @change="handleBgImageSelect" />
            <el-button type="primary" @click="$refs.bgImageInput.click()" :loading="bgUploading">
              选择背景图片
            </el-button>
            <div style="color: #909399; font-size: 12px; margin-top: 8px">
              图片将铺满整个画布，设定后不可在画布上直接操作
            </div>
          </div>
        </el-tab-pane>
        <el-tab-pane label="背景颜色" name="color">
          <div style="margin-top: 16px; text-align: center">
            <el-color-picker v-model="bgColorPick" show-alpha size="large" />
            <div style="margin-top: 16px">
              <el-button type="primary" @click="applyBackgroundColor(bgColorPick)">
                应用背景色
              </el-button>
            </div>
          </div>
        </el-tab-pane>
        <el-tab-pane label="页码" name="pagenumber">
          <div style="margin-top: 16px; text-align: center">
            <div style="color: #606266; font-size: 14px; margin-bottom: 12px">
              在页面右下角显示阿拉伯数字页码
            </div>
            <div style="background: #f0f2f5; border-radius: 6px; padding: 12px; margin-bottom: 16px">
              <div style="display: flex; align-items: center; justify-content: center; gap: 16px">
                <div style="width: 120px; height: 68px; background: #fff; border: 1px solid #dcdfe6; border-radius: 4px; position: relative; display: flex; align-items: center; justify-content: center">
                  <span style="font-size: 16px; color: #666">页码预览</span>
                  <span style="position: absolute; right: 8px; bottom: 4px; font-size: 12px; color: #999">1</span>
                </div>
                <div style="text-align: left; font-size: 12px; color: #909399; line-height: 1.8">
                  <div>• 位于页面右下角</div>
                  <div>• 自动编号，删除页面后自动更新</div>
                  <div>• 不可在画布上直接选中编辑</div>
                </div>
              </div>
            </div>
            <el-button type="primary" @click="handleApplyPageNumbers">
              显示页码
            </el-button>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="clearBackground" type="danger">清除背景</el-button>
        <el-button v-if="bgTab === 'pagenumber'" @click="clearPageNumbers" type="danger">清除页码</el-button>
        <el-button @click="showBackgroundDialog = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 页码跳转按钮对话框 -->
    <el-dialog v-model="showPageLinkDialog" title="插入页码跳转按钮" width="440px">
      <div style="margin-top: 16px">
        <div style="background: #f0f2f5; border-radius: 6px; padding: 12px; margin-bottom: 16px">
          <div style="display: flex; align-items: center; justify-content: center; gap: 16px">
            <div style="width: 140px; height: 40px; background: rgba(64,158,255,0.15); border: 1.5px dashed #409EFF; border-radius: 6px; display: flex; align-items: center; justify-content: center">
              <span style="color: #409EFF; font-size: 14px">→ 第3页</span>
            </div>
            <div style="text-align: left; font-size: 12px; color: #909399; line-height: 1.8">
              <div>• 编辑模式下可见（蓝色虚线框）</div>
              <div>• 查看模式下透明，点击可跳转</div>
              <div>• 可在画布上拖动定位</div>
            </div>
          </div>
        </div>
        <el-form label-width="100px">
          <el-form-item label="跳转目标页">
            <el-select v-model="pageLinkTarget" placeholder="选择目标页码" style="width: 100%">
              <el-option v-for="p in totalPages" :key="p" :label="'第 ' + p + ' 页'" :value="p" />
            </el-select>
          </el-form-item>
          <el-form-item label="按钮文字">
            <el-input v-model="pageLinkLabel" :placeholder="'可选，留空则显示 → 第 ' + pageLinkTarget + ' 页'" />
          </el-form-item>
        </el-form>
        <!-- 应用范围 -->
        <div style="padding: 12px; background: #f5f7fa; border-radius: 6px; margin-top: 8px">
          <div style="font-size: 14px; font-weight: 500; margin-bottom: 8px; color: #303133">应用范围</div>
          <el-radio-group v-model="pageLinkRange">
            <el-radio value="current">仅当前页（第 {{ currentPageIndex + 1 }} 页）</el-radio>
            <el-radio value="range">指定范围</el-radio>
          </el-radio-group>
          <div v-if="pageLinkRange === 'range'" style="margin-top: 10px; display: flex; align-items: center; gap: 8px">
            <span style="font-size: 13px; color: #606266; white-space: nowrap">第</span>
            <el-input-number v-model="pageLinkRangeStart" :min="1" :max="pages.length" size="small" style="width: 100px" />
            <span style="font-size: 13px; color: #606266; white-space: nowrap">页 ~ 第</span>
            <el-input-number v-model="pageLinkRangeEnd" :min="pageLinkRangeStart" :max="pages.length" size="small" style="width: 100px" />
            <span style="font-size: 13px; color: #606266; white-space: nowrap">页</span>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="showPageLinkDialog = false">取消</el-button>
        <el-button type="primary" @click="confirmInsertPageLink({ pages, currentPageIndex, saveCurrentPage, loadPage, updateThumbnail, refreshAllThumbnails })">插入跳转按钮</el-button>
      </template>
    </el-dialog>

    <!-- 插入目录对话框 -->
    <el-dialog v-model="tocTabs.showTocInsertDialog.value" title="插入目录页签" width="420px">
      <div style="background: #f0f2f5; border-radius: 6px; padding: 12px; margin-bottom: 16px">
        <div style="display: flex; align-items: center; justify-content: center; gap: 16px">
          <div style="width: 200px; height: 36px; background: #fff; border: 1px solid #dcdfe6; border-radius: 4px; display: flex; overflow: hidden">
            <div v-for="i in 5" :key="i" style="flex: 1; display: flex; align-items: center; justify-content: center; border-right: 1px solid #eee; font-size: 11px; color: #666">
              {{ i }}
            </div>
          </div>
          <div style="text-align: left; font-size: 12px; color: #909399; line-height: 1.8">
            <div>• 自动均分页码范围</div>
            <div>• 双击矩形可编辑属性</div>
          </div>
        </div>
      </div>
      <el-form label-width="100px">
        <el-form-item label="目录数量">
          <el-input-number v-model="tocTabs.tocInsertCount.value" :min="2" :max="20" />
        </el-form-item>
        <el-form-item label="排列方向">
          <el-radio-group v-model="tocTabs.tocInsertDirection.value">
            <el-radio value="horizontal">横向</el-radio>
            <el-radio value="vertical">纵向</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="tocTabs.showTocInsertDialog.value = false">取消</el-button>
        <el-button type="primary" @click="tocTabs.confirmInsertToc(pages.length)">确认插入</el-button>
      </template>
    </el-dialog>

    <!-- 编辑目录项对话框 -->
    <el-dialog v-model="tocTabs.showTocEditDialog.value" title="编辑目录项" width="560px">
      <el-form label-width="100px">
        <el-form-item label="目录标题">
          <el-input v-model="tocTabs.editForm.value.title" placeholder="请输入标题" />
        </el-form-item>
        <el-form-item label="页码范围">
          <div style="width: 100%">
            <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 12px">
              <span style="font-size: 13px; color: #606266">第</span>
              <el-input-number v-model="tocTabs.editForm.value.startPage" :min="1" :max="tocTabs.editForm.value.endPage" size="small" style="width: 100px" />
              <span style="font-size: 13px; color: #606266">页 ~ 第</span>
              <el-input-number v-model="tocTabs.editForm.value.endPage" :min="tocTabs.editForm.value.startPage" :max="pages.length" size="small" style="width: 100px" />
              <span style="font-size: 13px; color: #606266">页</span>
            </div>
            <!-- 可视化页码分布条 -->
            <div style="width: 100%; height: 32px; background: #f5f7fa; border-radius: 4px; display: flex; overflow: hidden; border: 1px solid #e4e7ed">
              <div v-for="(item, idx) in getEditTocItems()" :key="idx"
                   :style="{
                     width: ((item.endPage - item.startPage + 1) / pages.length * 100) + '%',
                     background: idx === tocTabs.editingItemIndex.value ? '#409EFF' : '#c0c4cc',
                     display: 'flex', alignItems: 'center', justifyContent: 'center',
                     fontSize: '11px', color: '#fff', overflow: 'hidden', whiteSpace: 'nowrap',
                     borderRight: '1px solid #fff'
                   }">
                {{ item.title }} ({{ item.startPage }}-{{ item.endPage }})
              </div>
            </div>
            <div style="font-size: 11px; color: #909399; margin-top: 4px">
              蓝色=当前编辑项 | 灰色=其他目录项范围（不可重叠）
            </div>
          </div>
        </el-form-item>
        <el-form-item label="字体大小">
          <el-input-number v-model="tocTabs.editForm.value.fontSize" :min="10" :max="36" />
        </el-form-item>
        <el-form-item label="焦点颜色">
          <div style="display: flex; align-items: center; gap: 8px">
            <el-color-picker v-model="tocTabs.editForm.value.focusColor" />
            <span style="font-size: 12px; color: #909399">当前页在范围内时显示的颜色</span>
          </div>
        </el-form-item>
        <el-form-item label="常态颜色">
          <div style="display: flex; align-items: center; gap: 8px">
            <el-color-picker v-model="tocTabs.editForm.value.normalColor" />
            <span style="font-size: 12px; color: #909399">非当前页时显示的颜色</span>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="tocTabs.showTocEditDialog.value = false">取消</el-button>
        <el-button type="primary" @click="tocTabs.confirmEditTocItem(pages.length)">确认</el-button>
      </template>
    </el-dialog>

    <!-- 目录设置对话框 -->
    <el-dialog v-model="tocTabs.showTocSettingDialog.value" title="目录设置" width="420px">
      <div style="background: #f0f2f5; border-radius: 6px; padding: 12px; margin-bottom: 16px; font-size: 12px; color: #909399; line-height: 1.8">
        <div>• 拖动目录条可移动位置</div>
        <div>• 拖动边缘/角可调整大小</div>
        <div>• 双击目录项可编辑属性</div>
      </div>
      <el-form label-width="100px">
        <el-form-item label="排列方向">
          <el-radio-group v-model="tocTabs.settingForm.value.direction">
            <el-radio value="horizontal">横向</el-radio>
            <el-radio value="vertical">纵向</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="目录数量">
          <el-input-number v-model="tocTabs.settingForm.value.itemCount" :min="1" :max="20" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="danger" @click="tocTabs.deleteTocTab(tocTabs.settingTocId.value)">删除目录</el-button>
        <el-button @click="tocTabs.showTocSettingDialog.value = false">取消</el-button>
        <el-button type="primary" @click="tocTabs.confirmTocSetting(pages.length)">确认</el-button>
      </template>
    </el-dialog>

    <!-- 超链接/PDF对话框 -->
    <el-dialog v-model="showLinkDialog" title="插入链接" width="480px" @close="resetLinkDialog">
      <el-tabs v-model="linkDialogTab">
        <el-tab-pane label="网页链接" name="url">
          <el-form label-width="80px" style="margin-top: 16px">
            <el-form-item label="链接地址">
              <el-input v-model="linkUrlInput" placeholder="请输入链接地址，如 https://example.com" />
            </el-form-item>
            <el-form-item label="显示文字">
              <el-input v-model="linkTextInput" placeholder="可选，留空则显示链接地址" />
            </el-form-item>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="PDF文件" name="pdf">
          <div style="margin-top: 16px">
            <el-upload
              ref="pdfUploadRef"
              :auto-upload="false"
              :limit="1"
              accept=".pdf"
              :on-change="handlePdfFileChange"
              :on-remove="handlePdfFileRemove"
              :file-list="pdfFileList"
            >
              <template #trigger>
                <el-button type="primary" size="small">选择PDF文件</el-button>
              </template>
              <template #tip>
                <div style="color: #909399; font-size: 12px; margin-top: 4px">
                  支持 .pdf 格式，最大 50MB
                </div>
              </template>
            </el-upload>
            <div v-if="pdfUploading" style="margin-top: 12px">
              <el-progress :percentage="100" :indeterminate="true" :show-text="false" />
              <span style="font-size: 12px; color: #909399">正在上传PDF文件...</span>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="showLinkDialog = false">取消</el-button>
        <el-button v-if="linkDialogTab === 'url'" type="primary" @click="confirmInsertLink" :disabled="!linkUrlInput">
          插入链接
        </el-button>
        <el-button v-if="linkDialogTab === 'pdf'" type="primary" @click="confirmInsertPdf" :disabled="!selectedPdfFile || pdfUploading" :loading="pdfUploading">
          插入PDF
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * Editor.vue - 画布编辑器主页面（编排层）
 */
import { ref, reactive, onMounted, onBeforeUnmount, nextTick, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { documentApi } from '../api'
import { ElMessage } from 'element-plus'
import { Download, DArrowLeft, DArrowRight, Clock, WarningFilled, FolderOpened, Plus } from '@element-plus/icons-vue'
import { fabric } from 'fabric'
import OnlyOfficeEditor from '../components/OnlyOfficeEditor.vue'

// ========== Composables ==========
import { useBackground } from './editor/useBackground'
import { useTextTools } from './editor/useTextTools'
import { useTable } from './editor/useTable'
import { useLinks } from './editor/useLinks'
import { useImageUpload } from './editor/useImageUpload'
import { useShortcuts } from './editor/useShortcuts'
import { usePages } from './editor/usePages'
import { useShapes } from './editor/useShapes'
import { usePageLinks } from './editor/usePageLinks'
import { useTocTabs } from '../composables/useTocTabs'

// 修复 tainted canvas
fabric.Image.prototype.crossOrigin = 'anonymous'

const CANVAS_W = 1280
const CANVAS_H = 720

// ========== 路由 & DOM引用 ==========
const route = useRoute()
const router = useRouter()
const canvasRef = ref(null)
const canvasWrapper = ref(null)
const imageInput = ref(null)

// ========== 编辑锁 ==========
const editSessionId = crypto.randomUUID ? crypto.randomUUID() : (Date.now().toString(36) + Math.random().toString(36).slice(2))
let lockInterval = null

async function acquireLock() {
  try {
    await documentApi.lockDocument(docId, editSessionId)
    return true
  } catch (e) {
    const msg = e?.response?.data?.detail || e?.message || '获取编辑锁失败'
    ElMessage.error(msg)
    return false
  }
}

async function releaseLock() {
  try {
    await documentApi.unlockDocument(docId, editSessionId)
  } catch (e) {
    console.warn('[Editor] 释放编辑锁失败:', e)
  }
}

// 浏览器关闭/标签页关闭时同步释放锁（使用 fetch keepalive）
// onBeforeUnmount 在直接关闭标签页时不会触发，需要 beforeunload 兜底
function releaseLockOnUnload() {
  if (!docId) return
  const token = localStorage.getItem('access_token')
  if (!token) return
  try {
    fetch('/api/documents/' + docId + '/release-lock', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + token
      },
      body: JSON.stringify({ session_id: editSessionId }),
      keepalive: true
    })
  } catch (e) {
    // keepalive fetch 失败时尝试 sendBeacon 兜底
    try {
      const blob = new Blob([JSON.stringify({ session_id: editSessionId })], { type: 'application/json' })
      // sendBeacon 无法设置 Authorization header，需将 token 放入 URL
      navigator.sendBeacon('/api/documents/' + docId + '/release-lock?token=' + encodeURIComponent(token), blob)
    } catch (e2) {
      // 最终兜底：忽略，依赖后端锁超时自动过期（3分钟）
    }
  }
}

// ========== V3 (OnlyOffice) 检测 ==========
const isV3 = ref(false)
const ooDirty = ref(false)
const ooSaving = ref(false)
const ooRestoring = ref(false)
const ooVersions = ref([])
const showSaveConfirm = ref(false)
const showVersionConfirm = ref(false)
const restoreTargetTime = ref('')
const restoreTargetTimestamp = ref(null)
const ooEditorRef = ref(null)

// 加载历史版本列表
async function loadVersions() {
  try {
    const res = await documentApi.getVersions(docId)
    ooVersions.value = res.data || []
  } catch (e) {
    console.warn('[Editor] 加载版本列表失败:', e)
  }
}

// 点击"完成编辑" — 始终弹窗确认
function onFinishEdit() {
  showSaveConfirm.value = true
}

// 保存并退出
async function doSaveAndExit() {
  ooSaving.value = true
  try {
    await documentApi.forceSave(docId)
    await new Promise(resolve => setTimeout(resolve, 2000)) // 等待保存回调完成
    showSaveConfirm.value = false
    ooDirty.value = false
    ElMessage.success('文档已保存')
    goBack()
  } catch (e) {
    console.error('[Editor] 保存失败:', e)
    ElMessage.error('保存失败，请稍后重试')
  } finally {
    ooSaving.value = false
  }
}

// 不保存退出
function doExitWithoutSave() {
  showSaveConfirm.value = false
  goBack()
}

// 点击恢复某个版本
function onRestoreVersion(timestamp) {
  const v = ooVersions.value.find(v => v.timestamp === timestamp)
  if (v) {
    restoreTargetTime.value = v.created_at
    restoreTargetTimestamp.value = timestamp
    showVersionConfirm.value = true
  }
}

// 确认恢复版本
async function doRestoreVersion() {
  ooRestoring.value = true
  try {
    await documentApi.restoreVersion(docId, restoreTargetTimestamp.value)
    showVersionConfirm.value = false
    ElMessage.success('版本已恢复，正在重新加载...')
    ooDirty.value = false
    await loadVersions()
    // 重新初始化编辑器
    if (ooEditorRef.value) {
      ooEditorRef.value.reinit()
    }
  } catch (e) {
    console.error('[Editor] 恢复版本失败:', e)
    ElMessage.error('恢复版本失败')
  } finally {
    ooRestoring.value = false
  }
}

// ========== 编辑器状态 ==========
const docTitle = ref('未命名文档')
const saving = ref(false)
const exporting = ref(false)
const hasSelected = ref(false)
const drawMode = ref(null)
const isDrawing = ref(false)
const drawRect = reactive({ left: 0, top: 0, width: 0, height: 0 })
let canvas = null
let docId = route.params.id

function onEditorError(err) {
  ElMessage.error('OnlyOffice 编辑器错误: ' + (err.message || '未知错误'))
}
let drawStartX = 0
let drawStartY = 0

// ========== 初始化 Composables ==========
const getCanvas = () => canvas

const {
  pages, currentPageIndex, setThumbRef,
  saveCurrentPage, loadPage, switchToPage,
  addPage, deletePage, movePage,
  updateThumbnail, refreshAllThumbnails, refreshPageNumbers
} = usePages(getCanvas)

const {
  showBackgroundDialog, bgColorPick, bgTab, bgUploading,
  bgPageRange, bgPageNumbers,
  openBackgroundDialog, applyBackgroundColor, clearBackground, handleBgImageSelect,
  applyPageNumbers, clearPageNumbers
} = useBackground(getCanvas, () => ({
  pages, currentPageIndex, saveCurrentPage, loadPage, updateThumbnail, refreshAllThumbnails
}))

const {
  showTextToolbar, textStyle,
  checkTextSelection, updateTextStyleFromSelection,
  applyTextStyle, toggleBold, toggleItalic, toggleUnderline, toggleLinethrough, setTextAlign
} = useTextTools(getCanvas)

const {
  showTableDialog, tableRows, tableCols,
  insertTable, handleTableDblClick, exitTableEditing, isEditingTable
} = useTable(getCanvas)

const {
  showLinkDialog, linkDialogTab, linkUrlInput, linkTextInput,
  selectedPdfFile, pdfFileList, pdfUploading,
  addLink, resetLinkDialog, handlePdfFileChange, handlePdfFileRemove,
  confirmInsertLink, confirmInsertPdf
} = useLinks(getCanvas)

const {
  handleImageUpload
} = useImageUpload(getCanvas)

const {
  handleKeyDown
} = useShortcuts(getCanvas)

const {
  createShape, getDrawModeLabel
} = useShapes(getCanvas)

const {
  showPageLinkDialog, pageLinkTarget, pageLinkLabel, totalPages,
  pageLinkRange, pageLinkRangeStart, pageLinkRangeEnd,
  openPageLinkDialog, confirmInsertPageLink
} = usePageLinks(getCanvas)

// ========== 目录页签 ==========
const tocTabs = useTocTabs()

// TOC 拖动/缩放状态
const tocDragState = ref(null) // { type: 'drag'|'resize', tocId, startX, startY, startXPct, startYPct, startWPct, startHPct }
let tocMovedDistance = 0

function getEditTocItems() {
  const toc = tocTabs.tocTabs.value.find(t => t.id === tocTabs.editingTocId.value)
  return toc ? toc.items : []
}

// TOC 拖动开始
function onTocMouseDown(e, toc) {
  e.preventDefault()
  tocMovedDistance = 0
  tocDragState.value = {
    type: 'drag',
    tocId: toc.id,
    startX: e.clientX,
    startY: e.clientY,
    startXPct: toc.position.xPct,
    startYPct: toc.position.yPct,
    startWPct: toc.position.wPct,
    startHPct: toc.position.hPct
  }
  document.addEventListener('mousemove', onTocMouseMove)
  document.addEventListener('mouseup', onTocMouseUp)
}

// TOC 边缘缩放开始
function onTocEdgeMouseDown(e, toc, edge) {
  tocMovedDistance = 0
  tocDragState.value = {
    type: 'edge',
    edge, // 'n','s','e','w','nw','ne','sw','se'
    tocId: toc.id,
    startX: e.clientX,
    startY: e.clientY,
    startXPct: toc.position.xPct,
    startYPct: toc.position.yPct,
    startWPct: toc.position.wPct,
    startHPct: toc.position.hPct
  }
  document.addEventListener('mousemove', onTocMouseMove)
  document.addEventListener('mouseup', onTocMouseUp)
}

function onTocMouseMove(e) {
  const state = tocDragState.value
  if (!state) return
  const dx = e.clientX - state.startX
  const dy = e.clientY - state.startY
  tocMovedDistance = Math.sqrt(dx * dx + dy * dy)

  const scale = canvasScale.value
  const dxPct = dx / (CANVAS_W * scale)
  const dyPct = dy / (CANVAS_H * scale)

  const toc = tocTabs.tocTabs.value.find(t => t.id === state.tocId)
  if (!toc) return

  const MIN_W = 0.05, MIN_H = 0.03

  if (state.type === 'drag') {
    toc.position.xPct = Math.max(0, Math.min(1 - toc.position.wPct, state.startXPct + dxPct))
    toc.position.yPct = Math.max(0, Math.min(1 - toc.position.hPct, state.startYPct + dyPct))
  } else if (state.type === 'edge') {
    const edge = state.edge
    // Horizontal resize
    if (edge.includes('w')) {
      const newXPct = Math.min(state.startXPct + dxPct, state.startXPct + state.startWPct - MIN_W)
      const newWPct = state.startWPct - (newXPct - state.startXPct)
      toc.position.xPct = Math.max(0, newXPct)
      toc.position.wPct = Math.max(MIN_W, newWPct)
    }
    if (edge.includes('e')) {
      const newWPct = Math.max(MIN_W, Math.min(1 - toc.position.xPct, state.startWPct + dxPct))
      toc.position.wPct = newWPct
    }
    // Vertical resize
    if (edge.includes('n')) {
      const newYPct = Math.min(state.startYPct + dyPct, state.startYPct + state.startHPct - MIN_H)
      const newHPct = state.startHPct - (newYPct - state.startYPct)
      toc.position.yPct = Math.max(0, newYPct)
      toc.position.hPct = Math.max(MIN_H, newHPct)
    }
    if (edge.includes('s')) {
      const newHPct = Math.max(MIN_H, Math.min(1 - toc.position.yPct, state.startHPct + dyPct))
      toc.position.hPct = newHPct
    }
  }
}

function onTocMouseUp() {
  tocDragState.value = null
  document.removeEventListener('mousemove', onTocMouseMove)
  document.removeEventListener('mouseup', onTocMouseUp)
}

// 双击保护（拖动后不触发双击编辑）
function onTocItemDblClick(tocId, idx) {
  if (tocMovedDistance > 5) return
  tocTabs.openTocEditDialog(tocId, idx)
}

// ========== 页码辅助 ==========
function handleApplyPageNumbers() {
  let targetIndexes
  if (bgPageRange.value === 'current') {
    targetIndexes = [currentPageIndex.value]
  } else if (bgPageRange.value === 'all') {
    targetIndexes = pages.value.map((_, i) => i)
  } else {
    targetIndexes = bgPageNumbers.value
      .map(num => num - 1)
      .filter(idx => idx >= 0 && idx < pages.value.length)
  }
  if (targetIndexes.length === 0) {
    ElMessage.warning('请选择至少一个页面')
    return
  }
  applyPageNumbers(targetIndexes)
}

// ========== 缩放控制 ==========
const scaleLevel = ref(100)
const autoFitScale = ref(0.6)
const zoomMode = ref('auto')

const canvasScale = computed(() => {
  if (zoomMode.value === 'auto') return autoFitScale.value
  return scaleLevel.value / 100
})

function calcAutoFitScale() {
  if (!canvasWrapper.value) return 0.6
  const wrapper = canvasWrapper.value
  const availW = wrapper.clientWidth - 40
  const availH = wrapper.clientHeight - 40
  return Math.min(availW / CANVAS_W, availH / CANVAS_H, 2)
}

function zoomIn() {
  zoomMode.value = 'manual'
  scaleLevel.value = Math.min(scaleLevel.value + 25, 200)
}

function zoomOut() {
  zoomMode.value = 'manual'
  scaleLevel.value = Math.max(scaleLevel.value - 25, 25)
}

function zoomFit() {
  zoomMode.value = 'auto'
  autoFitScale.value = calcAutoFitScale()
  scaleLevel.value = Math.round(autoFitScale.value * 100)
}

function goBack() {
  // 先停止续锁
  if (lockInterval) { clearInterval(lockInterval); lockInterval = null }
  // 先导航，释放锁在后台异步执行（不阻塞退出）
  router.push('/documents')
  // 后台释放锁（fire-and-forget，由 beforeunload 兜底保证）
  releaseLock()
}

// ========== 画布初始化 ==========
function initCanvas() {
  if (!fabric) {
    ElMessage.error('画布引擎未加载，请刷新页面')
    return
  }
  canvas = new fabric.Canvas(canvasRef.value, {
    backgroundColor: '#fff',
    selection: true,
    width: CANVAS_W,
    height: CANVAS_H,
    enableRetinaScaling: true
  })

  canvas.on('selection:created', () => {
    hasSelected.value = true
    checkTextSelection(true)
    updateTextStyleFromSelection()
  })
  canvas.on('selection:updated', () => {
    checkTextSelection(true)
    updateTextStyleFromSelection()
  })
  canvas.on('selection:cleared', () => {
    hasSelected.value = false
    showTextToolbar.value = false
    exitTableEditing()
  })

  canvas.on('mouse:down', onFabricMouseDown)
  canvas.on('mouse:move', onFabricMouseMove)
  canvas.on('mouse:up', onFabricMouseUp)
  canvas.on('mouse:dblclick', handleTableDblClick)

  canvas.on('object:modified', () => updateThumbnail(currentPageIndex.value))
  canvas.on('object:added', () => {
    updateThumbnail(currentPageIndex.value)
    canvas.getObjects().forEach(obj => {
      if (obj.isPdfLink || obj.linkUrl) {
        canvas.bringToFront(obj)
      }
    })
  })
  canvas.on('object:removed', () => updateThumbnail(currentPageIndex.value))
}

// ========== 鼠标绘制交互 ==========
function onFabricMouseDown(opt) {
  if (canvas) {
    const activeObj = canvas.getActiveObject()
    if (activeObj && (activeObj.type === 'textbox' || activeObj.type === 'i-text' || activeObj.type === 'text')) {
      activeObj.lockMovementX = !!activeObj.isEditing
      activeObj.lockMovementY = !!activeObj.isEditing
    }
  }
  if (!drawMode.value) return
  const pointer = canvas.getPointer(opt.e)
  drawStartX = pointer.x
  drawStartY = pointer.y
  isDrawing.value = true
  drawRect.left = pointer.x
  drawRect.top = pointer.y
  drawRect.width = 0
  drawRect.height = 0
}

function onFabricMouseMove(opt) {
  if (!isDrawing.value) return
  const pointer = canvas.getPointer(opt.e)
  drawRect.left = Math.min(drawStartX, pointer.x)
  drawRect.top = Math.min(drawStartY, pointer.y)
  drawRect.width = Math.abs(pointer.x - drawStartX)
  drawRect.height = Math.abs(pointer.y - drawStartY)
}

function onFabricMouseUp(opt) {
  if (!isDrawing.value) return
  isDrawing.value = false
  const pointer = canvas.getPointer(opt.e)
  let w = Math.abs(pointer.x - drawStartX)
  let h = Math.abs(pointer.y - drawStartY)
  let left = Math.min(drawStartX, pointer.x)
  let top = Math.min(drawStartY, pointer.y)
  if (w < 30) w = 200
  if (h < 20) h = 40
  if (drawMode.value === 'text') {
    createTextBox(left, top, w, h)
  } else if (drawMode.value === 'rect' || drawMode.value === 'circle') {
    createShape(drawMode.value, left, top, w, h)
  }
  drawMode.value = null
  canvas.defaultCursor = 'default'
  canvas.hoverCursor = 'move'
}

function startDrawText() {
  if (!canvas) return
  canvas.discardActiveObject()
  canvas.renderAll()
  drawMode.value = 'text'
  canvas.defaultCursor = 'crosshair'
  canvas.hoverCursor = 'crosshair'
  ElMessage.info('请在画布上拖拽绘制文本框区域')
}

function startDrawShape(type) {
  if (!canvas) return
  canvas.discardActiveObject()
  canvas.renderAll()
  drawMode.value = type
  canvas.defaultCursor = 'crosshair'
  canvas.hoverCursor = 'crosshair'
  ElMessage.info(`请在画布上拖拽绘制${getDrawModeLabel(type)}`)
}

function createTextBox(left, top, width, height) {
  const w = Math.max(width, 150)
  const textbox = new fabric.Textbox('请输入文本', {
    left, top, width: w,
    fontSize: 20, fill: '#333', fontFamily: 'Arial, sans-serif',
    editable: true, borderColor: '#409EFF', cornerColor: '#409EFF',
    cornerSize: 6, transparentCorners: false,
  })
  canvas.add(textbox)
  canvas.setActiveObject(textbox)
  canvas.renderAll()
  setTimeout(() => {
    textbox.enterEditing()
    textbox.selectAll()
    canvas.renderAll()
  }, 100)
}

function triggerImageUpload() {
  if (!canvas) return
  imageInput.value.click()
}

function deleteSelected() {
  if (!canvas) return
  const activeObj = canvas.getActiveObject()
  if (!activeObj) return
  if (activeObj.isTableGroup && activeObj.type === 'group') {
    canvas.remove(activeObj)
    canvas.discardActiveObject()
    canvas.renderAll()
    hasSelected.value = false
    return
  }
  if (isEditingTable()) {
    ElMessage.info('请先退出表格编辑（点击表格外部）再删除表格')
    return
  }
  const activeObjects = canvas.getActiveObjects()
  if (activeObjects.length === 0) return
  activeObjects.forEach(obj => canvas.remove(obj))
  canvas.discardActiveObject()
  canvas.renderAll()
  hasSelected.value = false
}

// ========== 加载文档 ==========
async function loadDoc() {
  try {
    const res = await documentApi.get(docId)
    docTitle.value = res.data.title || '未命名文档'
    let content = res.data.content
    if (typeof content === 'string') {
      try { content = JSON.parse(content) } catch (e) { content = {} }
    }

    // ─── 强制所有文档使用 OnlyOffice (V3) 编辑模式 ───
    // 不再使用 V1/V2 fabric.js 编辑器
    isV3.value = true
    console.log('[Editor] 强制 OnlyOffice 模式')
    loadVersions()
    return

    if (content && content.pages && Array.isArray(content.pages)) {
      pages.value = content.pages
      // 加载目录数据
      tocTabs.fromJSONObject(content.tocTabs || [])
      currentPageIndex.value = 0
      loadPage(0)
    } else if (content && content.objects) {
      pages.value = [content]
      currentPageIndex.value = 0
      loadPage(0)
    } else {
      pages.value = [{}]
      currentPageIndex.value = 0
    }
    nextTick(() => refreshAllThumbnails())
  } catch (e) {
    console.error('加载文档失败:', e)
    pages.value = [{}]
    currentPageIndex.value = 0
  }
}

// ========== 导出PPT ==========
async function exportPptx() {
  if (!docId) { ElMessage.warning('请先保存文档'); return }
  exporting.value = true
  try {
    saveCurrentPage()
    const content = JSON.stringify({ pages: pages.value, tocTabs: tocTabs.toJSONObject() })
    await documentApi.update(docId, { title: docTitle.value, content })
    const token = localStorage.getItem('access_token')
    const url = `/api/documents/${docId}/export?token=${encodeURIComponent(token)}`
    const link = document.createElement('a')
    link.href = url
    link.download = `${docTitle.value}.pptx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    ElMessage.success('正在导出PPT文件...')
  } catch (err) {
    console.error('导出失败:', err)
    ElMessage.error('导出失败')
  } finally {
    exporting.value = false
  }
}

// ========== 保存文档 ==========
async function saveDoc() {
  if (!canvas) return
  saving.value = true
  try {
    saveCurrentPage()
    const content = JSON.stringify({ pages: pages.value, tocTabs: tocTabs.toJSONObject() })
    const data = { title: docTitle.value, content }
    if (docId) {
      await documentApi.update(docId, data)
    } else {
      const res = await documentApi.create(data)
      docId = res.data.id
    }
    ElMessage.success('保存成功')
  } catch (e) {
    console.error('保存失败:', e)
    ElMessage.error('保存失败')
  } finally {
    saving.value = false
  }
}

// ========== 支持文档管理（V3 OnlyOffice） ==========
const showSupportDrawer = ref(false)
const supportFiles = ref([])
const supportFilesLoading = ref(false)

async function openSupportFiles() {
  showSupportDrawer.value = true
  await loadSupportFiles()
}

async function loadSupportFiles() {
  supportFilesLoading.value = true
  try {
    const res = await documentApi.getLinkedFiles(docId)
    supportFiles.value = res.data || []
  } catch (e) {
    console.error('[Editor] 加载支持文档失败:', e)
  } finally {
    supportFilesLoading.value = false
  }
}

async function onSupportFileChange(uploadFile) {
  if (!uploadFile?.raw) return
  try {
    await documentApi.uploadSupportFile(docId, uploadFile.raw)
    ElMessage.success('文件上传成功')
    await loadSupportFiles()
  } catch (e) {
    console.error('[Editor] 上传支持文档失败:', e)
    ElMessage.error('上传失败')
  }
}

function viewSupportFile(fileId) {
  // 在新浏览器标签页打开纯全屏查看器
  const url = '/linked-file/' + fileId
  window.open(url, '_blank')
}

function copySupportFileLink(fileId) {
  const url = `${window.location.origin}/linked-file/${fileId}`
  copyToClipboard(url)
}

async function deleteSupportFile(fileId) {
  try {
    await documentApi.deleteLinkedFile(fileId)
    ElMessage.success('文件已删除')
    await loadSupportFiles()
  } catch (e) {
    console.error('[Editor] 删除支持文档失败:', e)
    ElMessage.error('删除失败')
  }
}

// ========== 剪贴板工具 ==========
function copyToClipboard(text) {
  navigator.clipboard.writeText(text).then(() => {
    ElMessage.success('链接已复制到剪贴板')
  }).catch(() => {
    // fallback
    const ta = document.createElement('textarea')
    ta.value = text
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    document.body.removeChild(ta)
    ElMessage.success('链接已复制到剪贴板')
  })
}

// ========== 编辑密码拦截 ==========
const needEditPassword = ref(false)
const editPasswordVerified = ref(false)
const editPasswordInput = ref('')
const editVerifying = ref(false)

async function checkEditPassword() {
  if (!docId) return
  try {
    const res = await documentApi.get(docId)
    if (res.data?.has_edit_password) {
      const key = `doc_edit_${docId}`
      if (sessionStorage.getItem(key)) {
        editPasswordVerified.value = true
      } else {
        needEditPassword.value = true
      }
    }
  } catch (e) { console.error(e) }
}

async function verifyEditPassword() {
  if (!editPasswordInput.value) { ElMessage.warning('请输入密码'); return }
  editVerifying.value = true
  try {
    await documentApi.verifyPassword(docId, { password: editPasswordInput.value, type: 'edit' })
    editPasswordVerified.value = true
    sessionStorage.setItem(`doc_edit_${docId}`, '1')
  } catch (e) {
    ElMessage.error('密码错误')
  } finally {
    editVerifying.value = false
  }
}

// ========== 生命周期 ==========
onMounted(async () => {
  if (docId) {
    await checkEditPassword()
    // 获取编辑锁（带 session_id 区分同用户不同标签页）
    const locked = await acquireLock()
    if (!locked) {
      // 锁获取失败 → 强制返回文档列表，不允许编辑
      router.replace('/documents')
      return
    }
    // 每 60 秒自动续锁
    lockInterval = setInterval(() => { acquireLock() }, 60000)
    // 浏览器关闭/标签页关闭时同步释放锁（兜底机制）
    window.addEventListener('beforeunload', releaseLockOnUnload)
  }
  await nextTick()
  initCanvas()
  if (docId) {
    await loadDoc()
  } else {
    pages.value = [{}]
    currentPageIndex.value = 0
  }
  await nextTick()
  updateThumbnail(0)
  zoomFit()
  window.addEventListener('keydown', (e) => handleKeyDown(e, deleteSelected))
})

onBeforeUnmount(() => {
  // 停止续锁
  if (lockInterval) { clearInterval(lockInterval); lockInterval = null }
  // 移除 beforeunload 监听
  window.removeEventListener('beforeunload', releaseLockOnUnload)
  // 后台释放锁（不阻塞卸载）
  releaseLock()
  if (canvas) canvas.dispose()
  window.removeEventListener('keydown', (e) => handleKeyDown(e, deleteSelected))
})
</script>

<style scoped>
.toc-overlay {
  z-index: 10;
}
.toc-item {
  transition: background 0.2s, transform 0.1s;
}
.toc-item:hover {
  filter: brightness(1.15);
}
.toc-delete-btn {
  position: absolute;
  top: -10px;
  right: -10px;
  width: 20px;
  height: 20px;
  background: #f56c6c;
  color: #fff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  cursor: pointer;
  z-index: 12;
  opacity: 0;
  transition: opacity 0.2s;
  line-height: 1;
}
.toc-overlay:hover .toc-delete-btn {
  opacity: 1;
}
.toc-delete-btn:hover {
  background: #e45656;
  transform: scale(1.2);
}
.toc-edge-handle {
  position: absolute;
  z-index: 11;
}
.toc-edge-n { top: -4px; left: 8px; right: 8px; height: 8px; cursor: n-resize; }
.toc-edge-s { bottom: -4px; left: 8px; right: 8px; height: 8px; cursor: s-resize; }
.toc-edge-w { left: -4px; top: 8px; bottom: 8px; width: 8px; cursor: w-resize; }
.toc-edge-e { right: -4px; top: 8px; bottom: 8px; width: 8px; cursor: e-resize; }
.toc-corner-nw { top: -5px; left: -5px; width: 12px; height: 12px; cursor: nw-resize; }
.toc-corner-ne { top: -5px; right: -5px; width: 12px; height: 12px; cursor: ne-resize; }
.toc-corner-sw { bottom: -5px; left: -5px; width: 12px; height: 12px; cursor: sw-resize; }
.toc-corner-se { bottom: -5px; right: -5px; width: 12px; height: 12px; cursor: se-resize; }
</style>
