"""Curated API contracts from pinned upstream client.rs; GET can mutate."""
OPS = {}


def add(name, path, query='', body='', write=False, method=None, defaults=None, multipart=False):
    q, b = query.split(), body.split()
    OPS[name] = dict(path='/v6/' + path, method=method or ('POST' if body else 'GET'),
                     query=[x.lstrip('!') for x in q], body=[x.lstrip('!') for x in b],
                     required=[x[1:] for x in q + b if x.startswith('!')],
                     write=write, defaults=defaults or {}, multipart=multipart)


P = 'page firstItem lastItem'
add('login-check', 'account/checkLoginInfo', defaults={'checkInit':'1'}, query='checkInit')
add('home', 'main/indexV8', P)
add('init', 'main/init')
add('page', 'page/dataList', '!url ' + P + ' title subTitle pageContext')
for name, url in [('hot','#/feed/hotList'),('digest','#/feed/digestList'),
                  ('news','#/feed/digestList?type=1'),('latest','#/feed/newestList'),
                  ('pictures-hot','#/feed/digestList?type=8&message_status=all'),
                  ('following','/user/followFeedList'),('topics-followed','#/topic/userFollowTagList?&title=我关注的话题')]:
    add(name,'page/dataList', P + ' url title subTitle pageContext',defaults={'url':url})
add('search','search','!searchValue type ' + P + ' show_flag sortType', defaults={'type':'all','show_flag':'1'})
add('suggest','search/suggestSearchWordsNew','!searchValue type')
add('hot-search','search','type refresh returnType',defaults={'type':'hotSearch','refresh':'0','returnType':'all'})
add('feed','feed/detail','!id _v2_post_token')
add('feed-editable','feed/changeDetail','!id rid noticeId fromApi',defaults={'rid':'','noticeId':'','fromApi':''})
add('replies','feed/replyList','!id '+P+' listType discussMode feedType blockStatus fromFeedAuthor',defaults={'listType':'lastupdate_desc','discussMode':'1','feedType':'feed','blockStatus':'0'})
add('replies-hot','feed/hotReplyList','!id '+P)
add('sub-replies','feed/replyList','!id '+P+' listType discussMode feedType blockStatus fromFeedAuthor',defaults={'listType':'','discussMode':'0','feedType':'feed_reply','blockStatus':'0','fromFeedAuthor':'0'})
add('reply','feed/replyDetail','!id')
add('feed-likes','feed/likeList','!id '+P+' listType',defaults={'listType':'lastupdate_desc'})
add('feed-forwards','feed/forwardList','!id type '+P,defaults={'type':'feed'})
add('feed-history','feed/changeHistoryList','!id')
for name, path in [('feed-like','feed/like'),('feed-unlike','feed/unlike'),('reply-like','feed/likeReply'),('reply-unlike','feed/unLikeReply')]:
    add(name,path,'!id detail','trace',True,defaults={'detail':'0','trace':''})
add('comment','feed/reply','!id type','!message pic _v2_post_token',True,defaults={'type':'feed'})
add('feed-delete','feed/deleteFeed','!id',write=True,method='POST')
add('reply-delete','feed/deleteReply','!id',write=True,method='POST')
for kind,field in [('feed','id'),('apk','id')]:
    add(kind+'-favorite',kind+'/favorite','!'+field,write=True)
    add(kind+'-unfavorite',kind+'/unFavorite','!'+field,write=True)

add('user','user/space','!uid')
add('user-profile','user/profile','!uid installTime showSettingTab')
for name,path in [('user-feeds','feedList'),('user-replies','replyList'),('user-articles','htmlFeedList'),
                  ('user-likes','likeList'),('user-questions','questionAndAnswerList'),
                  ('user-albums','albumList'),('user-products','productAlbumList'),
                  ('user-apk-follows','apkFollowList'),('user-ratings','apkRatingList'),
                  ('user-discovery','discoveryList'),('user-forums','forumFollowList'),
                  ('user-follows','followList'),('user-fans','fansList'),('user-remarks','remarkList')]:
    add(name,'user/'+path,'!uid '+P+' isIncludeTop isSpecialFollow isFriend showAnonymous')
add('users-search','user/search','!q '+P)
add('user-follow','user/follow','!uid',write=True,method='POST')
add('user-unfollow','user/unfollow','!uid',write=True)
add('user-special-follow','user/specialFollowUser','!uid !special',write=True,method='POST')
add('user-remove-follower','user/cancelFollower','!uid',write=True,method='POST')
add('user-remark','user/updateRemark',body='!uid !name',write=True)
add('profile-update','account/changeProfile',body='!key !value',write=True)
add('cover-update','account/changeAvatarCover',body='!url',write=True)
for name,path in [('blacklist','blackList'),('ignorelist','ignoreList'),('limitlist','limitList'),('history','hitHistoryList'),('history-recent','recentHistoryList')]:
    add(name,'user/'+path,P+' type')
for name,path in [('user-block','addToBlackList'),('user-unblock','removeFromBlackList'),('user-ignore','addToIgnoreList'),('user-unignore','removeFromIgnoreList')]:
    add(name,'user/'+path,'!uid',write=True)

add('topic','topic/newTagDetail','!tag')
add('topic-feeds','topic/tagFeedList','!tag '+P+' listType blockStatus',defaults={'listType':'lastupdate_desc','blockStatus':'0'})
add('topic-device-feeds','topic/deviceFeedList','!tag '+P+' listType',defaults={'listType':'lastupdate_desc'})
add('topics','topic/tagList',P+' sort',defaults={'sort':'hot'})
add('topics-search','feed/searchTag','q '+P+' recentIds')
for name,path in [('topic-follow','followTag'),('topic-unfollow','unFollowTag')]:
    add(name,'feed/'+path,'!tag',write=True)
add('question-answers','question/answerList','!id sort '+P,defaults={'sort':'new'})
add('question-follow','question/follow','!id',write=True)
add('question-unfollow','question/unFollow','!id',write=True)
add('question-invite','question/inviteAnswer',body='!uid !questionId',write=True,multipart=True)
add('vote-comments','vote/commentList','!fid '+P)
add('vote','vote/createUserVote',body='!id anonymous_status',write=True,defaults={'anonymous_status':'0'})

add('favorites','favorite/list',P+' type',defaults={'type':'feed'})
add('collections','collection/list','uid '+P+' showDefault id type',defaults={'showDefault':'1'})
add('collection','collection/detail','!id')
add('collection-items','collection/itemlist','!id '+P+' listType',defaults={'listType':'allFeedType'})
add('collection-create','collection/create',body='!title description pic isOpen sourceId',write=True,multipart=True,defaults={'description':'','pic':'','isOpen':'0','sourceId':''})
add('collection-update','collection/update',body='!id title description pic isOpen',write=True)
add('collection-delete','collection/delete',body='!id',write=True)
add('collection-add','collection/addItem',body='!id !targetId cancelId type trace',write=True,defaults={'cancelId':'','type':'feed','trace':''})
add('collection-remove','collection/removeItem',body='!itemId',write=True)
add('collection-clean','collection/removeUnUseItem',body='!colId',write=True)
for action,path in [('follow','follow'),('unfollow','unFollow'),('like','like'),('unlike','unLike')]:
    add('collection-'+action,'collection/'+path,'!id',write=True)

add('notifications-count','notification/checkCount')
for name,path in [('notifications-comments','list'),('notifications-at','atMeList'),('notifications-reply-at','atCommentMeList'),('notifications-likes','feedLikeList'),('notifications-follows','contactsFollowList')]:
    add(name,'notification/'+path,P)
add('notifications-clear','notification/clearCount','!type',write=True,method='POST')
add('messages','message/list',P)
add('messages-recent','message/recentChatUser',P)
add('chat','message/chat','!ukey '+P)
add('message-send','message/send','!uid quick_reply','message message_pic message_extra',True,defaults={'quick_reply':'1','message':'','message_pic':'','message_extra':''},multipart=True)
add('chat-read','message/read','!ukey',write=True)
add('chat-delete','message/deleteChat','!ukey',write=True)

add('apk','apk/detail','!id')
add('apk-comments','apk/commentList','!id '+P+' listType',defaults={'listType':'lastupdate_desc'})
add('apk-comment','apk/comment','!id','!message',True)
for name,path in [('apk-discoverers','discovererList'),('apk-rating-users','ratingUserList'),('apk-versions','downloadVersionList'),('apk-url','url'),('apk-qr','qr')]:
    add(name,'apk/'+path,'!id '+P)
add('apk-recommend','apk/recommendList','apkType title subTitle '+P,defaults={'apkType':'1'})
add('apk-gifts','apk/giftList','apkId '+P)
add('apk-search','apk/search','searchType q tag developer apkType rankType '+P)
add('apk-rate','apk/rating','!id !value',write=True)
add('apk-download-verify','apk/downloadVerify',body='!apkName !requestUrl !downloadUrl',write=True)

add('product','product/detail','id name')
add('product-config','product/config','!id')
add('product-versions','product/getVersionList','!product_id')
add('product-brands','product/brandList')
add('product-categories','product/categoryList')
add('products','product/productList','!id type '+P)
add('product-media','product/mediaList','!id type is_recommend '+P)
add('product-rating-chart','product/ratingChart','!id')
add('product-wish-list','product/wishList','!id '+P,method='POST')
add('product-buy-list','product/buyList','!id '+P,method='POST')
for name,path in [('product-wish','changeWishStatus'),('product-follow','changeFollowStatus')]:
    add(name,'product/'+path,body='!id !status',write=True)
for name,path in [('compare-add','addConfigCompare'),('compare-remove','removeConfigCompare')]:
    add(name,'product/'+path,body='!config_id',write=True)
add('secondhand-brands','erShou/brandList')
add('secondhand-products','erShou/productList','!id listType '+P)

add('dyh','dyh/detail','!dyhId')
add('dyhs','dyh/list',P+' type shareType')
add('dyh-feeds','dyhArticle/list','!dyhId type '+P)
for name,path in [('dyh-follows','dyhFollowList'),('dyh-subscriptions','dyhSubscribe'),('dyh-editors','editorDyhList')]:
    add(name,'user/'+path,P+' showNews showType')
add('dyh-follow','dyh/follow','!dyhId',write=True)
add('dyh-unfollow','dyh/unFollow','!dyhId',write=True)
add('dyh-share','dyh/includeFeed',body='!dyhId !feedId type',write=True)
add('events','event/list',P)
add('event','event/detail','!id')
add('live','live/detail','!id')
add('live-follow','live/follow','!id',write=True)
add('live-unfollow','live/unFollow','!id',write=True)

add('albums','album/list','listType '+P)
add('albums-search','album/search','!q '+P)
add('album','album/detail','!id')
add('album-replies','album/replyList','!id '+P)
add('album-create','album/create',body='!title intro cover',write=True)
add('album-edit','album/edit','!id','title intro cover',True)
add('album-add-apk','album/addApk','!id','!packageName title url note displayOrder logo',True)
add('album-remove-apk','album/delApk','!id','!packageName',True)
for name,path in [('headlines','main/headline'),('updates','main/updateList'),('editor-choice','feed/editorChoiceList'),('pictures','picture/list')]:
    add(name,path,P+' tag')

add('goods-hot-search','goods/searchHotWords')
add('goods-search','goods/search','!keyword sortName sort isCoupon '+P)
add('goods','goods/detail','!id')
add('goods-prepare','goods/addGoods',body='!url',write=True)
add('goods-list-types','goodsList/listType')
add('goods-lists','goodsList/list','uid goodsId '+P)
add('goods-store','goods/goodsStoreItemList','!uid '+P)
add('goods-list-create','goodsList/create',body='!title message cover top_limit is_open_vote list_type targetId targetType',write=True)
add('goods-list-edit','goodsList/edit',body='!id title message cover top_limit is_open_vote list_type',write=True)
add('goods-list-add','goodsList/addGoods',body='!feedId !goodsId note pic',write=True)
add('goods-list-delete-items','goodsList/deleteItems',body='!cancelFeedId !goodsId',write=True)
add('goods-list-edit-item','goodsList/editGoodsItem',body='!feedId !goodsId note pic',write=True)
add('goods-list-vote','goodsList/vote',body='!id !item_id !value',write=True)
add('goods-list-bind','goodsList/bindFeedToGoodsList',body='!feedId !goodsListId',write=True)
add('cards','account/loadConfig','key refresh',defaults={'key':'my_page_card_config','refresh':'0'})
add('cards-manager','account/myPageCardManage','key',defaults={'key':'my_page_card_config'})
add('config-update','account/updateConfig',body='!key !value',write=True)
