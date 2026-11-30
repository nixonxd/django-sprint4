from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post, User


POSTS_PER_PAGE = 10


def visible_posts(user=None):
    visible = Q(is_published=True, category__is_published=True,
                pub_date__lte=timezone.now())
    if user and user.is_authenticated:
        visible |= Q(author=user)
    return Post.objects.select_related(
        'author', 'category', 'location',
    ).filter(visible)


def posts_for_list(user=None):
    posts = visible_posts(user)
    return posts.annotate(comment_count=Count('comments')).order_by(
        '-pub_date', '-pk',
    )


def post_page(request, posts):
    return Paginator(posts, POSTS_PER_PAGE).get_page(request.GET.get('page'))


def index(request):
    return render(request, 'blog/index.html', {
        'page_obj': post_page(request, posts_for_list()),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True,
    )
    posts = posts_for_list().filter(category=category)
    return render(request, 'blog/category.html', {
        'category': category, 'page_obj': post_page(request, posts),
    })


def profile(request, username):
    author = get_object_or_404(User, username=username)
    posts = posts_for_list(request.user).filter(author=author)
    return render(request, 'blog/profile.html', {
        'profile': author, 'page_obj': post_page(request, posts),
    })


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST if request.method == 'POST' else None,
                       instance=request.user)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def post_detail(request, post_id):
    post = get_object_or_404(visible_posts(request.user), pk=post_id)
    return render_detail(request, post, CommentForm())


def render_detail(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post, 'form': form,
        'comments': post.comments.select_related('author'),
    })


@login_required
def write_post(request, post_id=None):
    post = None
    if post_id is not None:
        post = get_object_or_404(Post, pk=post_id)
        if post.author_id != request.user.pk:
            return redirect('blog:post_detail', post_id)
    form = PostForm(request.POST if request.method == 'POST' else None,
                    request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        saved = form.save(commit=False)
        saved.author = request.user
        saved.save()
        if post_id is not None:
            return redirect('blog:post_detail', post_id)
        return redirect('blog:profile', request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', request.user.username)
    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_object_or_404(visible_posts(request.user), pk=post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id)
    return render_detail(request, post, form)


@login_required
def change_comment(request, post_id, comment_id, delete=False):
    comment = get_object_or_404(
        Comment, pk=comment_id, post_id=post_id, author=request.user,
    )
    if delete:
        if request.method == 'POST':
            comment.delete()
            return redirect('blog:post_detail', post_id)
        return render(request, 'blog/comment.html', {'comment': comment})
    form = CommentForm(request.POST if request.method == 'POST' else None,
                       instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment, 'form': form,
    })
