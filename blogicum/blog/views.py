from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, UpdateView

from .forms import CommentForm, PostForm
from .models import Category, Comment, Post


POSTS_PER_PAGE = 10


def with_comment_count(queryset):
    return queryset.annotate(comment_count=Count('comments'))


def get_page(request, queryset):
    return Paginator(queryset, POSTS_PER_PAGE).get_page(
        request.GET.get('page')
    )


def get_public_posts(queryset=None):
    posts = Post.objects.all() if queryset is None else queryset
    return with_comment_count(
        posts.filter(
            is_published=True,
            pub_date__lte=timezone.now(),
            category__is_published=True,
        ).select_related('author', 'category', 'location')
    ).order_by('-pub_date')


def get_post_for_user(post_id, user):
    if user.is_authenticated:
        own_post = get_public_posts().filter(
            pk=post_id,
            author=user,
        ).first()
        if own_post is not None:
            return own_post
        own_post = (
            with_comment_count(
                Post.objects.select_related(
                    'author', 'category', 'location'
                )
            )
            .filter(pk=post_id, author=user)
            .first()
        )
        if own_post is not None:
            return own_post
    return get_object_or_404(get_public_posts(), pk=post_id)


def index(request):
    page_obj = get_page(request, get_public_posts())
    return render(request, 'blog/index.html', {'page_obj': page_obj})


def post_detail(request, post_id):
    post = get_post_for_user(post_id, request.user)
    return render_post_detail(request, post)


def render_post_detail(request, post):
    return render(
        request,
        'blog/detail.html',
        {
            'post': post,
            'comments': post.comments.select_related('author').all(),
            'form': CommentForm(),
        },
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    posts = get_public_posts().filter(category=category)
    page_obj = get_page(request, posts)
    return render(
        request,
        'blog/category.html',
        {'category': category, 'page_obj': page_obj},
    )


def profile(request, username):
    user = get_object_or_404(get_user_model(), username=username)
    if not request.user.is_authenticated or request.user.id != user.id:
        posts = get_public_posts().filter(author=user)
    else:
        posts = with_comment_count(
            Post.objects.filter(author=user).select_related(
                'author', 'category', 'location'
            )
        ).order_by('-pub_date')
    page_obj = get_page(request, posts)
    return render(
        request,
        'blog/profile.html',
        {'profile': user, 'page_obj': page_obj},
    )


class RegistrationView(CreateView):
    form_class = UserCreationForm
    template_name = 'registration/registration_form.html'
    success_url = reverse_lazy('login')


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = get_user_model()
    fields = ('first_name', 'last_name', 'username', 'email')
    template_name = 'blog/user.html'
    success_url = reverse_lazy('blog:index')

    def get_object(self, queryset=None):
        return self.request.user

    def get_success_url(self):
        return reverse(
            'blog:profile',
            kwargs={'username': self.request.user.username},
        )


@login_required
def post_create(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def post_edit(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.id:
        return redirect('blog:post_detail', post_id=post.pk)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.pk)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def post_delete(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.id and not request.user.is_staff:
        return redirect('blog:post_detail', post_id=post.pk)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    return render(
        request,
        'blog/create.html',
        {'form': PostForm(instance=post)},
    )


@login_required
def add_comment(request, post_id):
    post = get_post_for_user(post_id, request.user)
    return handle_add_comment(request, post)


def handle_add_comment(request, post):
    form = CommentForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
            return redirect('blog:post_detail', post_id=post.pk)
        return render(
            request,
            'blog/detail.html',
            {
                'post': post,
                'comments': post.comments.select_related('author').all(),
                'form': form,
            },
        )
    return redirect('blog:post_detail', post_id=post.pk)


@login_required
def comment_edit(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author_id != request.user.id:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(
        request,
        'blog/comment.html',
        {'comment': comment, 'form': form},
    )


@login_required
def comment_delete(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author_id != request.user.id:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(
        request,
        'blog/comment.html',
        {'comment': comment},
    )
